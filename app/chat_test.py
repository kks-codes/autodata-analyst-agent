import time

import httpx
from dotenv import dotenv_values

env = dotenv_values(".env")
BASE = "http://127.0.0.1:8000"


def ask(name, key, question):
    headers = {"X-API-Key": key} if key else {}
    r = httpx.post(f"{BASE}/chat", json={"question": question}, headers=headers, timeout=100)
    print(f"\n[{name}] {question}")
    print("  status:", r.status_code)
    if r.status_code == 200:
        body = r.json()
        print("  tools:", [s["tool"] for s in body["steps"]], "| charts:", len(body["images"]))
        print("  answer:", (body["answer"] or "")[:200])
    else:
        print("  detail:", r.json().get("detail"))
    time.sleep(2)  # free-tier rate limit


ask("Acme", env["ACME_API_KEY"], "How many orders do we have?")
ask("Globex", env["GLOBEX_API_KEY"], "How many orders do we have?")
ask("Acme", env["ACME_API_KEY"], "How many days do customers have to return a product?")
ask("Globex", env["GLOBEX_API_KEY"], "How many days do customers have to return a product?")
ask("Acme", env["ACME_API_KEY"], "Show me a bar chart of the top 5 product categories by revenue")
ask("no key", None, "How many orders do we have?")
ask("Acme", env["ACME_API_KEY"], "x" * 600)