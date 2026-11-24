import asyncio
import ipaddress
import socket
from io import BytesIO
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

MAX_BYTES = 5 * 1024 * 1024  # refuse anything bigger than 5 MB
MAX_REDIRECTS = 3
TIMEOUT_SECONDS = 10.0


class UnsafeURLError(ValueError):
    """Raised when a URL is not allowed or can't be fetched safely."""


async def _check_url_is_public(url: str) -> None:
    """Block non-http(s) URLs and any hostname that points to a private/internal address."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise UnsafeURLError("Only http and https URLs are allowed.")
    host = parsed.hostname
    if not host:
        raise UnsafeURLError("URL has no hostname.")

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise UnsafeURLError("Could not resolve that hostname.")

    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.version == 6 and ip.ipv4_mapped:  # ::ffff:127.0.0.1 style tricks
            ip = ip.ipv4_mapped
        if not ip.is_global:  # private, loopback, link-local, reserved...
            raise UnsafeURLError("That address is not a public internet address.")


def extract_pdf_text(data: bytes) -> str:
    """Pull text out of PDF bytes, page by page."""
    reader = PdfReader(BytesIO(data))
    pages = [(page.extract_text() or "") for page in reader.pages]
    return "\n".join(pages)


def extract_html_text(html: str) -> str:
    """Pull readable text out of a web page, dropping scripts, styles and menus."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        tag.decompose()
    return soup.get_text(" ")


async def fetch_url_text(url: str) -> str:
    """Safely download a URL (web page or PDF) and return its text."""
    async with httpx.AsyncClient(follow_redirects=False, timeout=TIMEOUT_SECONDS) as client:
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            await _check_url_is_public(current)  # re-check at EVERY hop
            async with client.stream("GET", current) as resp:
                if resp.is_redirect:
                    location = resp.headers.get("location")
                    if not location:
                        raise UnsafeURLError("Redirect with no location.")
                    current = urljoin(current, location)
                    continue

                resp.raise_for_status()
                body = b""
                async for piece in resp.aiter_bytes():
                    body += piece
                    if len(body) > MAX_BYTES:
                        raise UnsafeURLError("File is too large (limit 5 MB).")
                content_type = resp.headers.get("content-type", "").lower()
                break
        else:
            raise UnsafeURLError("Too many redirects.")

    if "pdf" in content_type or current.lower().endswith(".pdf"):
        return extract_pdf_text(body)
    return extract_html_text(body.decode("utf-8", errors="ignore"))


if __name__ == "__main__":
    async def main():
        tests = [
            "http://127.0.0.1",
            "http://localhost:8000",
            "http://169.254.169.254/latest/meta-data/",
            "file:///etc/passwd",
            "https://example.com",
        ]
        for url in tests:
            try:
                text = await fetch_url_text(url)
                print("OK     ", url, "->", len(text), "chars:", text.strip()[:50])
            except Exception as e:
                print("BLOCKED", url, "->", e)

    asyncio.run(main())