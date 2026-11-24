import base64
import io
import json

import gradio as gr
import httpx
from PIL import Image

API_URL = "http://127.0.0.1:8000/chat/stream"


def decode_images(b64_list):
    """Turn the base64 strings from the API into pictures Gradio can show."""
    pictures = []
    for b64 in b64_list:
        if b64.startswith("data:"):  # in case it comes as a data URI
            b64 = b64.split(",", 1)[1]
        pictures.append(Image.open(io.BytesIO(base64.b64decode(b64))))
    return pictures

def as_text(content):
    """Gradio may store message content as text or as a list of parts."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    return ""


SKIP_PREFIXES = ("Thinking", "Using tool", "Error", "Could not reach", "Paste your API key")


def build_history(history):
    """Last 6 chat turns, text only. Skips status messages and errors."""
    turns = []
    for m in history:
        text = as_text(m.get("content")).strip()
        if m.get("role") not in ("user", "assistant") or not text:
            continue
        if m["role"] == "assistant" and text.startswith(SKIP_PREFIXES):
            continue
        turns.append({"role": m["role"], "content": text[:1500]})
    return turns[-6:]


def ask(question, history, api_key):
    question = (question or "").strip()
    past = [
        {"role": m["role"], "content": as_text(m.get("content"))}
        for m in (history or [])
    ]
    if not question:
        yield past, [], ""
        return

    prior = build_history(past)  # taken BEFORE the new question is added
    shown = past + [
        {"role": "user", "content": question},
        {"role": "assistant", "content": "Thinking..."},
    ]

    def snap():
        return [dict(m) for m in shown]  # a fresh copy each time

    yield snap(), [], ""

    if not api_key.strip():
        shown[-1]["content"] = "Paste your API key in the box at the top first."
        yield snap(), [], ""
        return

    try:
        with httpx.stream(
            "POST",
            API_URL,
            json={"question": question, "history": prior},
            headers={"X-API-Key": api_key.strip()},
            timeout=120,
        ) as r:
            if r.status_code != 200:
                r.read()
                try:
                    detail = r.json().get("detail")
                except Exception:
                    detail = r.text[:200]
                shown[-1]["content"] = f"Error {r.status_code}: {detail}"
                yield snap(), [], ""
                return

            for line in r.iter_lines():
                if not line.startswith("data: "):
                    continue
                event = json.loads(line[len("data: "):])

                if event["type"] == "status":
                    shown[-1]["content"] = event["message"]
                    yield snap(), [], ""
                elif event["type"] == "tool":
                    shown[-1]["content"] = f"Using tool: {event['tool']}..."
                    yield snap(), [], ""
                elif event["type"] == "done":
                    shown[-1]["content"] = event["answer"] or "(no answer)"
                    yield snap(), decode_images(event.get("images", [])), ""
                elif event["type"] == "error":
                    msg = event.get("message") or event.get("detail") or str(event)
                    shown[-1]["content"] = f"Error: {msg}"
                    yield snap(), [], ""
    except httpx.HTTPError as e:
        shown[-1]["content"] = f"Could not reach the API. Is the server running? ({e})"
        yield snap(), [], ""


with gr.Blocks(title="Autodata Analyst Agent") as demo:
    gr.Markdown("# Autodata Analyst Agent")
    api_key = gr.Textbox(label="API key", type="password")
    chatbot = gr.Chatbot(height=420)
    charts = gr.Gallery(label="Charts", columns=2)
    question = gr.Textbox(
        label="Ask a question",
        placeholder="e.g. What is our total sales amount?",
    )
    question.submit(ask, [question, chatbot, api_key], [chatbot, charts, question])

demo.launch()