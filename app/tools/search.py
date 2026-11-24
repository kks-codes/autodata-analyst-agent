import asyncio

from sqlalchemy import text

from app.db.session import get_tenant_session
from app.tools.embedder import embed_query


async def search_documents(tenant_id: str, question: str, top_k: int = 3) -> list[dict]:
    """Return the top_k chunks closest in meaning to the question, for this tenant only."""
    vec = await asyncio.to_thread(embed_query, question)
    vec_text = "[" + ",".join(str(x) for x in vec) + "]"

    async with get_tenant_session(tenant_id) as session:
        result = await session.execute(
            text(
                """
                SELECT source, chunk_index, content,
                       1 - (embedding <=> CAST(:q AS vector)) AS score
                FROM documents
                ORDER BY embedding <=> CAST(:q AS vector)
                LIMIT :k
                """
            ),
            {"q": vec_text, "k": top_k},
        )
        return [dict(row) for row in result.mappings().all()]


ACME = "11111111-1111-1111-1111-111111111111"
GLOBEX = "22222222-2222-2222-2222-222222222222"

if __name__ == "__main__":

    async def main():
        question = "How many days do I have to return a product?"
        for name, tid in [("Acme", ACME), ("Globex", GLOBEX)]:
            hits = await search_documents(tid, question)
            print(f"--- {name} ---")
            for h in hits:
                print(round(h["score"], 3), h["source"], "->", h["content"][:70])

    asyncio.run(main())