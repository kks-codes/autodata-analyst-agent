import asyncio

from sqlalchemy import text

from app.db.session import get_tenant_session
from app.tools.chunker import chunk_text
from app.tools.embedder import embed_texts
from app.tools.loaders import extract_pdf_text, fetch_url_text


class EmptyDocumentError(ValueError):
    """Raised when no text could be extracted (e.g. a scanned PDF)."""


async def ingest_text(tenant_id: str, source: str, raw_text: str) -> int:
    """Chunk, embed and save text for one tenant. Returns the number of chunks saved."""
    chunks = chunk_text(raw_text)
    if not chunks:
        raise EmptyDocumentError("No readable text found in this document.")

    # Embedding is heavy CPU work, so run it in a thread to avoid freezing the server
    vectors = await asyncio.to_thread(embed_texts, chunks)

    rows = [
        {
            "tenant_id": tenant_id,
            "source": source,
            "chunk_index": i,
            "content": chunk,
            "embedding": "[" + ",".join(str(x) for x in vec) + "]",
        }
        for i, (chunk, vec) in enumerate(zip(chunks, vectors))
    ]

    async with get_tenant_session(tenant_id) as session:
        # Re-ingesting the same source replaces the old chunks instead of duplicating them
        await session.execute(
            text("DELETE FROM documents WHERE source = :source"), {"source": source}
        )
        await session.execute(
            text(
                """
                INSERT INTO documents (tenant_id, source, chunk_index, content, embedding)
                VALUES (CAST(:tenant_id AS uuid), :source, :chunk_index, :content,
                        CAST(:embedding AS vector))
                """
            ),
            rows,
        )
        await session.commit()
    return len(chunks)


async def ingest_pdf_bytes(tenant_id: str, filename: str, data: bytes) -> int:
    return await ingest_text(tenant_id, filename, extract_pdf_text(data))


async def ingest_url(tenant_id: str, url: str) -> int:
    return await ingest_text(tenant_id, url, await fetch_url_text(url))


ACME = "11111111-1111-1111-1111-111111111111"
GLOBEX = "22222222-2222-2222-2222-222222222222"

if __name__ == "__main__":

    async def main():
        acme_doc = (
            "Acme refund policy. Customers can return any product within 30 days "
            "for a full refund. Refunds are paid back to the original payment method. "
            "Acme support is open Monday to Friday, 9am to 5pm."
        )
        globex_doc = (
            "Globex refund policy. Customers can return products within 14 days "
            "for store credit only. Globex support is available 24 hours a day by chat."
        )
        print("Acme saved chunks:  ", await ingest_text(ACME, "acme-policy.txt", acme_doc))
        print("Globex saved chunks:", await ingest_text(GLOBEX, "globex-policy.txt", globex_doc))

        for name, tid in [("Acme", ACME), ("Globex", GLOBEX)]:
            async with get_tenant_session(tid) as session:
                result = await session.execute(text("SELECT source, count(*) FROM documents GROUP BY source"))
                print(name, "can see:", result.all())

    asyncio.run(main())