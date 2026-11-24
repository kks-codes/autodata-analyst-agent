import ast

ALLOWED_MODULES = {"math", "statistics", "datetime", "decimal", "collections", "itertools"}

BLOCKED_NAMES = {
    "open", "exec", "eval", "compile", "__import__", "input", "breakpoint",
    "globals", "locals", "vars", "getattr", "setattr", "delattr",
    "help", "exit", "quit", "memoryview",
}

# Attribute names that lead to files, processes, the import system, or string-format tricks
BLOCKED_ATTRS = {
    "sys", "os", "modules", "builtins", "codecs", "io", "system", "popen",
    "subprocess", "importlib", "open", "format", "format_map", "mro",
}

# Attribute prefixes: "_" = dunder/private, gi_/cr_/ag_ = generator/coroutine internals,
# f_ = frames, tb_ = tracebacks, co_ = code objects
BLOCKED_ATTR_PREFIXES = ("_", "gi_", "cr_", "ag_", "f_", "tb_", "co_")


class UnsafeCodeError(ValueError):
    """Raised when LLM-written code is rejected before running."""


def _check_module(name: str) -> None:
    if name.split(".")[0] not in ALLOWED_MODULES:
        raise UnsafeCodeError(f"Import of '{name}' is not allowed.")


def validate_code(code: str) -> None:
    """Raise UnsafeCodeError if the code uses anything we don't allow."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise UnsafeCodeError(f"Syntax error: {e.msg} (line {e.lineno})")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                _check_module(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level != 0 or node.module is None:
                raise UnsafeCodeError("Relative imports are not allowed.")
            _check_module(node.module)
            for alias in node.names:
                if (
                    alias.name == "*"
                    or alias.name.startswith(BLOCKED_ATTR_PREFIXES)
                    or alias.name in BLOCKED_ATTRS
                ):
                    raise UnsafeCodeError(f"Importing '{alias.name}' is not allowed.")
        elif isinstance(node, ast.Name):
            if node.id in BLOCKED_NAMES or (node.id.startswith("__") and node.id.endswith("__")):
                raise UnsafeCodeError(f"Using '{node.id}' is not allowed.")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith(BLOCKED_ATTR_PREFIXES) or node.attr in BLOCKED_ATTRS:
                raise UnsafeCodeError(f"Accessing '.{node.attr}' is not allowed.")


if __name__ == "__main__":
    # (name, code, should_be_blocked)
    tests = [
        ("normal math", "import math\nprint(math.sqrt(16))", False),
        ("uses data", "total = sum(r['amount'] for r in data)\nprint(total)", False),
        ("f-string with format spec", "x = 5\nprint(f'{x:.2f}')", False),
        ("percent formatting", "print('%d items' % 3)", False),
        ("import os", "import os\nprint(os.listdir('.'))", True),
        ("from os import", "from os import path", True),
        ("open a file", "print(open('/etc/hosts').read())", True),
        ("exec", "exec('print(1)')", True),
        ("getattr", "getattr(data, 'x')", True),
        ("__import__", "__import__('os')", True),
        ("dunder walk", "print(().__class__.__bases__)", True),
        ("statistics.sys back door", "import statistics\nstatistics.sys.modules['os']", True),
        ("star import", "from math import *", True),
        ("generator frame", "g = (x for x in [1])\nprint(g.gi_frame)", True),
        ("str.format", "print('{0.__class__}'.format(5))", True),
        ("f-string dunder", "print(f'{5.__class__}')", True),
        ("mro without underscores", "print(int.mro())", True),
    ]
    for name, code, should_block in tests:
        try:
            validate_code(code)
            blocked = False
        except UnsafeCodeError:
            blocked = True
        print("PASS" if blocked == should_block else "FAIL", "-", name)