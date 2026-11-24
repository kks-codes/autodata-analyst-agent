import httpx
from dotenv import dotenv_values

env = dotenv_values(".env")
BASE = "http://127.0.0.1:8000"

ACME = "11111111-1111-1111-1111-111111111111"
GLOBEX = "22222222-2222-2222-2222-222222222222"

tests = [
    ("no key", {}, 401),
    ("wrong key", {"X-API-Key": "adk_not_a_real_key"}, 401),
    ("Acme key", {"X-API-Key": env["ACME_API_KEY"]}, 200),
    ("Globex key", {"X-API-Key": env["GLOBEX_API_KEY"]}, 200),
    ("Acme key + fake tenant header", {"X-API-Key": env["ACME_API_KEY"], "X-Tenant-Id": GLOBEX}, 200),
]

for name, headers, expected_status in tests:
    r = httpx.get(f"{BASE}/whoami", headers=headers)
    body = r.json()
    tenant = body.get("tenant_id", "-")
    who = {ACME: "Acme", GLOBEX: "Globex"}.get(tenant, tenant)
    ok = "PASS" if r.status_code == expected_status else "FAIL"
    print(f"{ok} - {name}: status {r.status_code}, tenant {who}")