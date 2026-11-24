import asyncio

from app.agent.tools_spec import TOOLS
from app.core.config import get_settings
from app.tools.sql_tool import client  # reuse the Groq client you already have

settings = get_settings()

SYSTEM = (
    "You are a data analyst assistant. Use the tools to answer. "
    "If a question needs no tool, answer directly."
)

QUESTIONS = [
    "What is our total sales amount?",
    "What is the refund policy?",
    "Show me a bar chart of sales by product",
    "Hi, how are you?",
]


async def main():
    for q in QUESTIONS:
        resp = await client.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": q},
            ],
            tools=TOOLS,
            tool_choice="auto",
            temperature=0,
        )
        msg = resp.choices[0].message
        if msg.tool_calls:
            for call in msg.tool_calls:
                print(q, "->", call.function.name, call.function.arguments)
        else:
            print(q, "-> (no tool)", (msg.content or "")[:60])


asyncio.run(main())