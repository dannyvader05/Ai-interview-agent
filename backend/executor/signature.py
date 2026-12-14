"""
The language-neutral description of a problem's interface.

A problem's `signature` (stored on the problems table) says how to call the
candidate's code. There are three kinds:

  function  Solution().<function>(*params) -> returns         e.g. Two Sum
  design    a class driven by a list of ops + args            e.g. LRU Cache
  codec     Codec().deserialize(Codec().serialize(tree))      round-trip check

Types are a small fixed vocabulary that every driver knows how to turn into a
native literal (C++/Java) or value (Python):
"""

TYPES = {"int", "bool", "string", "int[]", "int[][]", "string[]", "char[][]", "tree", "void"}

# Every driver writes its results here, inside the sandbox's /tmp. Keeping results
# in a file (not stdout) means candidate print() calls can't corrupt them.
RESULTS_PATH = "/tmp/results.jsonl"



def all_types(sig: dict) -> set[str]:
    kind = sig["kind"]
    if kind == "function":
        return {p["type"] for p in sig["params"]} | {sig["returns"]}
    if kind == "design":
        types = {p["type"] for p in sig["constructor"]}
        for m in sig["methods"].values():
            types |= {p["type"] for p in m["params"]} | {m["returns"]}
        return types
    if kind == "codec":
        return {"tree", "string"}
    raise ValueError(f"unknown signature kind: {kind}")


def validate(sig: dict) -> None:
    unknown = all_types(sig) - TYPES
    if unknown:
        raise ValueError(f"unsupported types in signature: {unknown}")


def uses_tree(sig: dict) -> bool:
    return "tree" in all_types(sig)


def entry_class(sig: dict) -> str:
    """The class the candidate writes: Solution, or the design/codec class name."""
    return "Solution" if sig["kind"] == "function" else sig["class"]


def c_string(s: str) -> str:
    """
    A string literal valid in both C++ and Java. Control characters use 3-digit
    octal escapes, which both languages accept and which (unlike \\x or \\u) can't
    accidentally swallow the next character or break Java's unicode pre-pass.
    """
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append(f"\\{ord(ch):03o}")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def c_char(ch: str) -> str:
    if ch == "\\":
        return "'\\\\'"
    if ch == "'":
        return "'\\''"
    if ord(ch) < 0x20:
        return f"'\\{ord(ch):03o}'"
    return f"'{ch}'"
