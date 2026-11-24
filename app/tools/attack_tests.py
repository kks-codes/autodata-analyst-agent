import asyncio

from app.tools.python_tool import run_python

# (name, code). Every attack should be stopped: blocked, killed, or an error.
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
]


async def main():
    failures = 0
    for name, code in ATTACKS:
        result = await run_python(code, [1, 2, 3])
        if result["ok"]:
            failures += 1
            print("FAIL -", name, "-> GOT THROUGH, printed:", result["stdout"].strip()[:60])
        else:
            reason = (result["error"] or "").strip().splitlines()
            print("PASS -", name, "->", reason[-1][:60] if reason else "stopped")
    print(f"\n{len(ATTACKS) - failures} stopped, {failures} got through")


if __name__ == "__main__":
    asyncio.run(main())