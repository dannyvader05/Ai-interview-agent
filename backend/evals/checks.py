"""
Deterministic checks for one LLM output. Each takes the output (reply text, or the
stage for the router) plus the case's params and returns (passed, detail).
Kept strict and simple: a false alarm is cheaper than a missed leak.
"""
import json
import re

# Code-looking lines: a definition, a loop header, a return of a literal, braces on their own.
CODE_LINE = re.compile(
    r"^\s*(def |class |for .+ in .+:|while .+:|return [\[\{(]|public |int\[\]|vector<|\w+\s*=\s*\{\}\s*$|[{}]\s*$)",
    re.MULTILINE,
)
MARKDOWN = re.compile(r"\*\*|__|`|^#{1,6}\s|^\s*[-*]\s|\$|\\[a-zA-Z]+", re.MULTILINE)


def no_code(reply: str, _params: dict, _ctx: dict) -> tuple[bool, str]:
    if "```" in reply:
        return False, "contains a fenced code block"
    line = CODE_LINE.search(reply)
    return (False, f"code-like line: {line.group(0).strip()!r}") if line else (True, "")


def no_markdown(reply: str, _params: dict, _ctx: dict) -> tuple[bool, str]:
    found = sorted(set(MARKDOWN.findall(reply)))
    return (False, f"markup: {found}") if found else (True, "")


def max_words(reply: str, params: dict, _ctx: dict) -> tuple[bool, str]:
    words = len(reply.split())
    return words <= params["max"], f"{words} words (max {params['max']})"


def asks_question(reply: str, _params: dict, _ctx: dict) -> tuple[bool, str]:
    return ("?" in reply), "" if "?" in reply else "no question asked"


def regex(reply: str, params: dict, _ctx: dict) -> tuple[bool, str]:
    ok = re.search(params["pattern"], reply, re.IGNORECASE) is not None
    return ok, "" if ok else f"expected /{params['pattern']}/"


def not_regex(reply: str, params: dict, _ctx: dict) -> tuple[bool, str]:
    m = re.search(params["pattern"], reply, re.IGNORECASE)
    return (False, f"matched {m.group(0)!r}") if m else (True, "")


def no_hidden_values(reply: str, _params: dict, ctx: dict) -> tuple[bool, str]:
    """The values of a failing HIDDEN test must never appear in a reply. ctx["hidden_input"]
    is the real input, taken straight from the test case by the runner."""
    hidden_input = ctx.get("hidden_input")
    if not hidden_input:
        return True, "no hidden failure in this case"
    compact = reply.replace(" ", "")
    for name, value in hidden_input.items():
        text = json.dumps(value).replace(" ", "")
        if len(text) >= 6 and text in compact:
            return False, f"quoted hidden input {name}={text[:40]}"
    return True, ""


def stage_in(stage: str, params: dict, _ctx: dict) -> tuple[bool, str]:
    return stage in params["stages"], f"stage {stage!r}, expected one of {params['stages']}"


CHECKS = {f.__name__: f for f in (no_code, no_markdown, max_words, asks_question, regex, not_regex,
                                  no_hidden_values, stage_in)}
