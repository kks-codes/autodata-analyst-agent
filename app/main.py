import asyncio
import json
import logging
import time
from collections import defaultdict, deque
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agent.loop import run_agent
from app.core.auth import get_current_tenant

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="AutoData Analyst Agent")

RATE_LIMIT = 6      
RATE_WINDOW = 60    
_hits = defaultdict(deque)


async def rate_limited_tenant(tenant_id: str = Depends(get_current_tenant)) -> str:
    now = time.monotonic()
    recent = _hits[tenant_id]
    while recent and now - recent[0] > RATE_WINDOW:
        recent.popleft()
    if len(recent) >= RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Too many questions. Please wait a minute.")
    recent.append(now)
    return tenant_id


class HistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=2000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    history: list[HistoryTurn] = Field(default_factory=list, max_length=6)


@app.get("/health")
async def health():
    return {"status": "ok"}

@app.post("/chat")
async def chat(req: ChatRequest, tenant_id: str = Depends(rate_limited_tenant)):
    try:
        out = await asyncio.wait_for(
            run_agent(tenant_id, req.question, history=[t.model_dump() for t in req.history]),
            timeout=90,
        )
    except Exception as e:
        logger.exception("REAL ERROR: %s: %s", type(e).__name__, e)
        if isinstance(e, asyncio.TimeoutError):
            raise HTTPException(status_code=504, detail="The agent took too long. Try a simpler question.")
        raise HTTPException(status_code=502, detail="The agent failed. Please try again.")
    return {
        "answer": out["answer"],
        "steps": [{"tool": s["tool"], "args": s["args"]} for s in out["steps"]],
        "images": out["images"],
    }


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest, tenant_id: str = Depends(rate_limited_tenant)):
    queue: asyncio.Queue = asyncio.Queue()

    async def on_event(event: dict):
        await queue.put(event)

    async def worker():
        try:
            await queue.put({"type": "status", "message": "Thinking..."})
            out = await asyncio.wait_for(
                run_agent(tenant_id, req.question, on_event, history=[t.model_dump() for t in req.history]),
                timeout=90,
            )
            await queue.put({"type": "done", "answer": out["answer"], "images": out["images"]})
        except Exception as e:
            logger.exception("REAL ERROR: %s: %s", type(e).__name__, e)
            if isinstance(e, asyncio.TimeoutError):
                detail = "The agent took too long. Try a simpler question."
            else:
                detail = "The agent failed. Please try again."
            await queue.put({"type": "error", "detail": detail})
        finally:
            await queue.put(None)  

    async def event_stream():
        task = asyncio.create_task(worker())
        try:
            while True:
                event = await queue.get()
                if event is None:
                    break
                yield f"data: {json.dumps(event)}\n\n"
        finally:
            task.cancel()  # if the client disconnects , the agent is stopped

    return StreamingResponse(
        event_stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )