import sys
import time
import re
import httpx
from dotenv import dotenv_values

env = dotenv_values(".env")
BASE = "http://127.0.0.1:8000"

# (company, question, true answer from the Neon check)
CHECKS = [
    ("ACME", "How many orders do we have?", "41746"),
    ("ACME", "What is our total sales amount?", "5163867.22"),
    ("ACME", "Which product category has the highest revenue?", "bed_bath_table"),
    ("ACME", "What is the average review score?", "4.17"),
    ("ACME", "How many orders were delivered?", "40501"),
    ("ACME", "How many orders were canceled?", "327"),
    ("ACME", "What is the most used payment type?", "credit_card"),
    ("ACME", "What is the average delivery time in days?", "8.8"),
    ("ACME", "How many unique customers do we have?", "40302"),
    ("ACME", "What percentage of delivered orders arrived late?", "5.9"),
    ("GLOBEX", "Which state has the most customers?", "RJ"),
]

only = {int(a) for a in sys.argv[1:]}

lines = []
matched = 0
asked = 0
for i, (company, question, truth) in enumerate(CHECKS, 1):
    if only and i not in only:
        continue
    asked += 1
    r = httpx.post(
        f"{BASE}/chat",
        json={"question": question},
        headers={"X-API-Key": env[f"{company}_API_KEY"]},
        timeout=100,
    )
    if r.status_code == 200:
        answer = r.json().get("answer") or ""
    else:
        answer = f"HTTP {r.status_code}"
    cleaned = answer.replace(",", "").replace("R$", "")
    ok = truth.lower() in cleaned.lower() or truth.lower() in cleaned.lower().replace(" ", "_")
    try:
        t = float(truth)
        nums = re.findall(r"-?\d+(?:\.\d+)?", cleaned)
        ok = ok or any(abs(float(n) - t) <= max(0.06, abs(t) * 0.001) for n in nums)
    except ValueError:
        pass
    matched += ok
    lines.append(
        f"Q{i} [{company}] {question}\n"
        f"   true:  {truth}\n"
        f"   agent: {answer[:200]}\n"
        f"   -> {'MATCH' if ok else 'CHECK BY HAND'}\n"
    )
    print(lines[-1])
    time.sleep(20)  

summary = f"{matched} of {asked} matched automatically"
print(summary)
out_file = "answer_check_rerun.txt" if only else "answer_check_results.txt"
with open(out_file, "w") as f:
    f.write("\n".join(lines) + "\n" + summary + "\n")