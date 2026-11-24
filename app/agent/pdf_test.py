import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

from app.db.session import get_tenant_session
from app.tools.ingest import ingest_pdf_bytes
from app.tools.search import search_documents

ACME = "11111111-1111-1111-1111-111111111111"
SOURCE = "test-sample.pdf"


async def main(path: str):
    data = Path(path).read_bytes()
    n = await ingest_pdf_bytes(ACME, SOURCE, data)
    print(f"Saved {n} chunks.")

    # Look at one chunk by eye: is the extracted text clean or garbled?
    async with get_tenant_session(ACME) as session:
        row = (
            await session.execute(
                text("SELECT content FROM documents WHERE source = :s AND chunk_index = :i"),
                {"s": SOURCE, "i": min(2, n - 1)},
            )
        ).first()
    print("\n--- sample chunk ---\n", row[0][:500], "\n--------------------")

    print("\nType a question and press Enter. Empty line = quit and clean up.")
    while True:
        q = input("\nquestion> ").strip()
        if not q:
            break
        hits = await search_documents(ACME, q, top_k=3)
        for h in hits:
            mark = "KEEP" if h["score"] >= 0.6 else "drop"
            print(f"  {mark} {h['score']:.3f}  {h['content'][:90]}")

    async with get_tenant_session(ACME) as session:
        await session.execute(text("DELETE FROM documents WHERE source = :s"), {"s": SOURCE})
        await session.commit()
    print("Cleaned up the test chunks.")


asyncio.run(main(sys.argv[1]))