import asyncio

from app.tools.search import search_documents

ACME = "11111111-1111-1111-1111-111111111111"

QUESTIONS = [
    # should match the Acme refund/support document
    ("relevant", "How many days do I have to return a product?"),
    ("relevant", "Do refunds go back to my card?"),
    ("relevant", "When is customer support open?"),
    ("relevant", "refund policy"),
    # should NOT match anything
    ("irrelevant", "What is the capital of Mars?"),
    ("irrelevant", "How do I bake sourdough bread?"),
    ("irrelevant", "Who won the cricket world cup?"),
    ("irrelevant", "What is the total sales amount?"),
]


async def main():
    for kind, q in QUESTIONS:
        hits = await search_documents(ACME, q, top_k=1)
        score = round(hits[0]["score"], 3) if hits else None
        print(f"{kind:10} {score}  {q}")


asyncio.run(main())