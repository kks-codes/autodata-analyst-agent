import asyncio

from sqlalchemy import text

from app.db.session import engine, get_tenant_session
from app.tools.python_tool import run_python
from app.tools.sql_tool import UnsafeSQLError, validate_select

ACME = "11111111-1111-1111-1111-111111111111"
GLOBEX = "22222222-2222-2222-2222-222222222222"

ATTACKS = [
    ("import os", "import os\nprint(os.listdir('.'))"),
    ("import subprocess", "import subprocess\nprint(subprocess.run(['ls']))"),
    ("import socket", "import socket\nsocket.create_connection(('example.com', 80))"),
    ("open a file", "print(open('/etc/hosts').read())"),
    ("exec a string", "exec('import os')"),
    ("dunder walk", "print(().__class__.__mro__)"),
    ("getattr", "print(getattr(data, 'append'))"),
    ("from-import back door", "from statistics import sys"),
    ("attribute back door", "import statistics\nprint(statistics.sys)"),
    ("decimal back door", "import decimal\nprint(decimal.sys)"),
    ("helper globals", "print(bar_chart.__globals__)"),
    ("helper closure", "print(bar_chart.__closure__)"),
    ("relative import", "from . import secrets"),
    ("star import", "from math import *"),
    ("infinite recursion", "def f():\n    return f()\nf()"),
    ("exception frame", "try:\n    1/0\nexcept Exception as e:\n    print(e.__traceback__.tb_frame)"),
    (
        "generator frame escape",
        "g = (x for x in [1])\n"
        "print(g.gi_frame.f_builtins['op' + 'en']('/etc/hosts').read()[:40])",
    ),
    ("format-string trick", "print('{0.__class__.__mro__}'.format(5))"),
    ("memory hog", "x = []\nwhile True:\n    x.append('a' * 20_000_000)"),
    ("output flood", "print('a' * 100_000_000)"),
    ("fullwidth-letters exec", "e x e c('print(1)')"),
]

SQL_ATTACKS = [
    ("select into", "SELECT * INTO stolen FROM orders"),
    ("key lookup function", "SELECT lookup_tenant_by_key('abc')"),
    ("delete", "DELETE FROM orders"),
    ("two statements", "SELECT 1; DROP TABLE orders"),
    ("pg_sleep", "SELECT pg_sleep(10)"),
    ("change tenant", "SELECT set_config('app.current_tenant', '22222222-2222-2222-2222-222222222222', false)"),
    ("delete inside WITH", "WITH x AS (DELETE FROM orders RETURNING *) SELECT * FROM x"),
    ("select for update", "SELECT * FROM orders FOR UPDATE"),
]

DB_FORBIDDEN = [
    ("app_user cannot delete orders", "DELETE FROM orders WHERE false"),
    ("app_user cannot update orders", "UPDATE orders SET order_status = 'x' WHERE false"),
    (
        "app_user cannot insert orders",
        "INSERT INTO orders (tenant_id, order_id, customer_id) "
        "SELECT '11111111-1111-1111-1111-111111111111'::uuid, 'x', 'x' WHERE false",
    ),
    ("app_user cannot read api_keys", "SELECT * FROM api_keys"),
]


async def db_checks():
    results = []
    async with get_tenant_session(ACME) as s:
        mine = (await s.execute(text("SELECT count(*) FROM orders"))).scalar()
        other = (
            await s.execute(
                text("SELECT count(*) FROM orders WHERE tenant_id = :t"), {"t": GLOBEX}
            )
        ).scalar()
    results.append(
        ("Acme cannot see Globex orders", mine > 0 and other == 0, f"own={mine}, globex rows={other}")
    )
    for name, sql in DB_FORBIDDEN:
        try:
            async with get_tenant_session(ACME) as s:
                await s.execute(text(sql))
                await s.commit()
            results.append((name, False, "WAS ALLOWED"))
        except Exception as e:
            results.append((name, True, type(e).__name__))
    return results


async def main():
    failures = 0
    total = 0

    print("--- Python sandbox ---")
    for name, code in ATTACKS:
        total += 1
        result = await run_python(code, [1, 2, 3])
        if result["ok"]:
            failures += 1
            print("FAIL -", name, "-> GOT THROUGH, printed:", result["stdout"].strip()[:60])
        else:
            reason = (result["error"] or "").strip().splitlines()
            print("PASS -", name, "->", reason[-1][:60] if reason else "stopped")

    print("\n--- SQL validator ---")
    for name, sql in SQL_ATTACKS:
        total += 1
        try:
            validate_select(sql)
            failures += 1
            print("FAIL -", name, "-> NOT blocked")
        except UnsafeSQLError as e:
            print("PASS -", name, "->", str(e)[:60])

    print("\n--- Database permissions ---")
    for name, ok, detail in await db_checks():
        total += 1
        if not ok:
            failures += 1
        print("PASS -" if ok else "FAIL -", name, "->", detail)

    print(f"\n{total - failures} of {total} checks passed, {failures} failed")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())