"""
Python driver: wraps the candidate's code in a program that runs every test case
and writes one JSON line per test to RESULTS_PATH.

The candidate code and tests are embedded as base64 so no quoting/escaping can
break the generated file. The candidate code is compiled under the filename
"solution.py", so error line numbers match what they see in the editor.
"""
import base64
import json

from ..signature import RESULTS_PATH, uses_tree

PY_TYPES = {
    "int": "int",
    "bool": "bool",
    "string": "str",
    "int[]": "List[int]",
    "int[][]": "List[List[int]]",
    "string[]": "List[str]",
    "char[][]": "List[List[str]]",
    "tree": "Optional[TreeNode]",
    "void": "None",
}

TREE_DOC = """# Definition for a binary tree node (already provided, don't redefine it):
# class TreeNode:
#     def __init__(self, val=0, left=None, right=None):
#         self.val = val
#         self.left = left
#         self.right = right

"""

# Names a LeetCode-style Python solution expects to have in scope.
PRELUDE = """
from typing import *
import collections, heapq, math, bisect, itertools, functools, string, re
from collections import deque, defaultdict, Counter, OrderedDict
from functools import lru_cache, cache
from heapq import heappush, heappop, heapify

class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right
"""

RUNNER = r'''
import base64, json, sys, time, resource, traceback
from collections import deque

SRC = base64.b64decode("__SRC__").decode()
TESTS = json.loads(base64.b64decode("__TESTS__"))
SIG = json.loads(base64.b64decode("__SIG__"))
PRELUDE = base64.b64decode("__PRELUDE__").decode()

sys.setrecursionlimit(10000)
ns = {"__name__": "solution"}
exec(PRELUDE, ns)
TreeNode = ns["TreeNode"]

try:
    code = compile(SRC, "solution.py", "exec")
except SyntaxError as e:
    print(f'  File "solution.py", line {e.lineno}\n    {(e.text or "").rstrip()}\n{type(e).__name__}: {e.msg}')
    sys.exit(100)  # exit code 100 = "compile error" for every language
exec(code, ns)

out = open("__RESULTS__", "w")

def emit(obj):
    out.write(json.dumps(obj) + "\n")
    out.flush()

def build_tree(vals):
    if not vals or vals[0] is None:
        return None
    root = TreeNode(vals[0])
    q, i = deque([root]), 1
    while q and i < len(vals):
        n = q.popleft()
        if i < len(vals) and vals[i] is not None:
            n.left = TreeNode(vals[i]); q.append(n.left)
        i += 1
        if i < len(vals) and vals[i] is not None:
            n.right = TreeNode(vals[i]); q.append(n.right)
        i += 1
    return root

def tree_to_list(root):
    res, q = [], deque([root])
    while q:
        n = q.popleft()
        if n is None:
            res.append(None)
            continue
        if len(res) > 100000:
            raise ValueError("returned tree is too large (cycle?)")
        res.append(n.val)
        q.append(n.left); q.append(n.right)
    while res and res[-1] is None:
        res.pop()
    return res

def to_arg(value, typ):
    return build_tree(value) if typ == "tree" else value

def from_ret(value, typ):
    if typ == "void":
        return None
    if typ == "tree":
        return tree_to_list(value)
    json.dumps(value)  # raises TypeError now if the return value isn't JSON-able
    return value

def error_text(e):
    # Report the deepest frame inside the candidate's file, not our runner.
    frames = [f for f in traceback.extract_tb(e.__traceback__) if f.filename == "solution.py"]
    where = f" (line {frames[-1].lineno})" if frames else ""
    return f"{type(e).__name__}: {e}{where}"

def run_function(inp):
    fn = getattr(ns["Solution"](), SIG["function"])
    args = [to_arg(inp[p["name"]], p["type"]) for p in SIG["params"]]
    t0 = time.perf_counter()
    r = fn(*args)
    ms = (time.perf_counter() - t0) * 1000
    return from_ret(r, SIG["returns"]), ms

def run_design(inp):
    ops, arg_lists = inp["ops"], inp["args"]
    ctor = [to_arg(v, p["type"]) for v, p in zip(arg_lists[0], SIG["constructor"])]
    t0 = time.perf_counter()
    obj = ns[SIG["class"]](*ctor)
    results = [None]
    for op, raw in zip(ops[1:], arg_lists[1:]):
        m = SIG["methods"][op]
        r = getattr(obj, op)(*[to_arg(v, p["type"]) for v, p in zip(raw, m["params"])])
        results.append(from_ret(r, m["returns"]))
    return results, (time.perf_counter() - t0) * 1000

def run_codec(inp):
    root = build_tree(inp["root"])
    codec = ns["Codec"]()
    t0 = time.perf_counter()
    r = codec.deserialize(codec.serialize(root))
    ms = (time.perf_counter() - t0) * 1000
    return tree_to_list(r), ms

RUN = {"function": run_function, "design": run_design, "codec": run_codec}[SIG["kind"]]

for i, test in enumerate(TESTS):
    try:
        actual, ms = RUN(test["input"])
        emit({"type": "test", "i": i, "actual": actual, "ms": round(ms, 3)})
    except Exception as e:
        emit({"type": "test", "i": i, "error": error_text(e)})

# ru_maxrss is the process's peak resident memory, in KB on Linux.
emit({"type": "meta", "memory_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
'''


def _b64(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


def build(signature: dict, code: str, tests: list[dict]) -> tuple[str, str]:
    """Returns (filename, source) for the sandbox to run."""
    source = (
        RUNNER.replace("__SRC__", _b64(code))
        .replace("__TESTS__", _b64(json.dumps(tests)))
        .replace("__SIG__", _b64(json.dumps(signature)))
        .replace("__PRELUDE__", _b64(PRELUDE))
        .replace("__RESULTS__", RESULTS_PATH)
    )
    return "main.py", source


def _params(params: list[dict]) -> str:
    return "".join(f", {p['name']}: {PY_TYPES[p['type']]}" for p in params)


def starter(signature: dict) -> str:
    kind = signature["kind"]
    if kind == "function":
        body = (
            "class Solution:\n"
            f"    def {signature['function']}(self{_params(signature['params'])}) -> {PY_TYPES[signature['returns']]}:\n"
            "        pass\n"
        )
    elif kind == "design":
        body = f"class {signature['class']}:\n\n"
        body += f"    def __init__(self{_params(signature['constructor'])}):\n        pass\n"
        for name, m in signature["methods"].items():
            body += f"\n    def {name}(self{_params(m['params'])}) -> {PY_TYPES[m['returns']]}:\n        pass\n"
    else:  # codec
        body = (
            "class Codec:\n\n"
            "    def serialize(self, root: Optional[TreeNode]) -> str:\n        pass\n\n"
            "    def deserialize(self, data: str) -> Optional[TreeNode]:\n        pass\n"
        )
    return (TREE_DOC if uses_tree(signature) else "") + body
