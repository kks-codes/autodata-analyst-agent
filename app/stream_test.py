import json
import time

import httpx
from dotenv import dotenv_values

env = dotenv_values(".env")
BASE = "http://127.0.0.1:8000"

# 1. a normal streamed question: events should arrive spread over several seconds
start = time.time()
with httpx.stream(
    "POST",
    f"{BASE}/chat/stream",
    json={"question": "Show me a bar chart of sales by product"},
    headers={"X-API-Key": env["ACME_API_KEY"]},
    timeout=100,
) as r:
    print("status:", r.status_code)
    for line in r.iter_lines():
        if not line.startswith("data: "):
            continue
        ev = json.loads(line[6:])
        t = round(time.time() - start, 1)
        if ev["type"] == "done":
            print(f"{t}s  done | answer: {ev['answer']} | charts: {len(ev['images'])}")
        else:
            print(f"{t}s ", ev)

# 2. no key: should be rejected before any streaming starts
r = httpx.post(f"{BASE}/chat/stream", json={"question": "hi"})
print("\nno key -> status:", r.status_code)