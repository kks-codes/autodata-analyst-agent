import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

from app.agent.loop import run_agent
from app.db.session import get_tenant_session
from app.tools.ingest import ingest_pdf_bytes

ACME = "11111111-1111-1111-1111-111111111111"
SOURCE = "test-sample.pdf"

QUESTIONS = [
    "What percentage of fee is refunded if I withdraw 20 days after the last date of admission?",
    "Can I get my refund in cash?",
    "Can I transfer my admission to a different programme?",
    "What is the hostel fee refund rule?",
]


async def main(path: str):
    await ingest_pdf_bytes(ACME, SOURCE, Path(path).read_bytes())
    try:
        for q in QUESTIONS:
            out = await run_agent(ACME, q)
            print(f"\nQ: {q}")
            print("  tools:", [s["tool"] for s in out["steps"]])
            print("  answer:", (out["answer"] or "")[:300])
            await asyncio.sleep(2)  # free-tier rate limit
    finally:
        async with get_tenant_session(ACME) as session:
            await session.execute(text("DELETE FROM documents WHERE source = :s"), {"s": SOURCE})
            await session.commit()
        print("\nCleaned up the test chunks.")


asyncio.run(main(sys.argv[1]))