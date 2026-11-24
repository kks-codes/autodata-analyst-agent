import asyncio
import base64
import json
import os
import resource
import signal
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

from app.tools.validator import UnsafeCodeError, validate_code

TIMEOUT_SECONDS = 10          # wall-clock limit
CPU_SECONDS = 5               # CPU-time limit
MAX_FILE_BYTES = 5_000_000    # no file (including output) can grow past 5 MB
MAX_OUTPUT_CHARS = 10_000     # what we send back to the LLM
MAX_IMAGES = 3

# Permanent folder for matplotlib's font cache (project root)
MPL_CACHE = Path(__file__).resolve().parents[2] / ".mpl_cache"
MPL_CACHE.mkdir(exist_ok=True)

# Our chart helpers, read as text and placed above the LLM's code
HELPERS_SOURCE = Path(__file__).with_name("chart_helpers.py").read_text()

# Runs before the LLM's code: loads the rows we pass in as a variable called `data`
PREAMBLE = """import json as _j
with open("data.json") as _f:
    data = _j.load(_f)
del _f, _j
"""


def _json_default(value):
    if isinstance(value, Decimal):  # SQL numeric columns come back as Decimal
        return float(value)
    return str(value)  # dates etc.


def _limit_resources():
    """Runs inside the child process, just before the LLM's code starts."""
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE_BYTES, MAX_FILE_BYTES))


async def run_python(code: str, data: object = None) -> dict:
    """Run LLM-written code in a separate, restricted process. Returns ok/stdout/error/images."""
    try:
        validate_code(code)
    except UnsafeCodeError as e:
        return {"ok": False, "stdout": "", "error": f"Blocked: {e}", "images": []}

    with tempfile.TemporaryDirectory(prefix="sandbox_") as workdir:
        work = Path(workdir)
        (work / "main.py").write_text(HELPERS_SOURCE + "\n" + PREAMBLE + code)
        (work / "data.json").write_text(json.dumps(data, default=_json_default))
        out_path = work / "stdout.txt"
        err_path = work / "stderr.txt"

        # Tiny environment: none of our secrets (DATABASE_URL, GROQ key) are passed in
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": workdir,
            "MPLBACKEND": "Agg",
            "MPLCONFIGDIR": str(MPL_CACHE),
        }

        timed_out = False
        with open(out_path, "wb") as out, open(err_path, "wb") as err:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, "-I", "main.py",
                cwd=workdir,
                env=env,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                preexec_fn=_limit_resources,
                start_new_session=True,  # own process group, so we can kill it cleanly
            )
            try:
                await asyncio.wait_for(proc.wait(), timeout=TIMEOUT_SECONDS)
            except asyncio.TimeoutError:
                timed_out = True
                os.killpg(proc.pid, signal.SIGKILL)
                await proc.wait()

        stdout = out_path.read_text(errors="replace")[:MAX_OUTPUT_CHARS]
        stderr = err_path.read_text(errors="replace")[-2000:]

        # Collect charts BEFORE the throwaway folder is deleted
        images = []
        for png in sorted(work.glob("chart_*.png"))[:MAX_IMAGES]:
            if png.stat().st_size <= MAX_FILE_BYTES:
                images.append(base64.b64encode(png.read_bytes()).decode())

    if timed_out:
        return {"ok": False, "stdout": stdout, "error": f"Timed out after {TIMEOUT_SECONDS}s", "images": []}
    if proc.returncode < 0:
        sig = signal.Signals(-proc.returncode).name
        return {"ok": False, "stdout": stdout, "error": f"Killed by limit ({sig})", "images": []}
    if proc.returncode != 0:
        return {"ok": False, "stdout": stdout, "error": stderr.strip(), "images": []}
    return {"ok": True, "stdout": stdout, "error": None, "images": images}


if __name__ == "__main__":

    async def main():
        rows = [{"amount": 10}, {"amount": 5.5}]
        tests = {
            "1. normal calculation": ('print(sum(r["amount"] for r in data))', rows),
            "2. infinite loop": ("while True:\n    pass", None),
            "3. bar chart": (
                "bar_chart(['Jan', 'Feb', 'Mar'], [10, 25, 18], title='Sales', ylabel='Amount')",
                None,
            ),
            "4. import matplotlib": ("import matplotlib.pyplot as plt\nplt.plot([1])", None),
            "5. use plt directly": ("plt.savefig('x.png')", None),
            "6. bad chart data": ("bar_chart(['a', 'b'], [1])", None),
        }
        for name, (code, d) in tests.items():
            result = await run_python(code, d)
            err = result["error"]
            short_err = err.strip().splitlines()[-1] if err else None
            print(name, "->", result["ok"], "|", short_err, "|", result["stdout"].strip(),
                  "| images:", len(result["images"]))
            if name.startswith("3.") and result["images"]:
                Path("chart_test.png").write_bytes(base64.b64decode(result["images"][0]))

    asyncio.run(main())