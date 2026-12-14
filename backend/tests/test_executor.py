"""
End-to-end tests for the code executor. Needs Docker running and the sandbox
images pulled (python -m executor.setup). Run from backend/:  pytest -q
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from executor import evaluate, starter_code
from tests.reference_solutions import SOLUTIONS


def _docker_up() -> bool:
    if not shutil.which("docker"):
        return False
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


pytestmark = pytest.mark.skipif(not _docker_up(), reason="Docker is not running")

PROBLEMS = {p["title"]: p for p in json.loads((Path(__file__).parent.parent / "seed_data.json").read_text())}


def run(title: str, language: str, code: str, include_hidden: bool = True):
    p = PROBLEMS[title]
    return evaluate(p["signature"], p["test_cases"], language, code, include_hidden)


# --- correct solutions must be accepted in every language ---

CASES = [(lang, title) for lang, sols in SOLUTIONS.items() for title in sols]


@pytest.mark.parametrize("language,title", CASES)
def test_reference_solution_accepted(language, title):
    r = run(title, language, SOLUTIONS[language][title])
    assert r.status == "accepted", (r.error, r.compile_output, r.tests)
    assert r.passed == r.total
    assert r.memory_kb and r.memory_kb > 0


# --- verdicts ---

def test_wrong_answer_points_at_first_failing_test():
    code = "class Solution:\n    def search(self, nums, target):\n        return 0\n"
    r = run("Binary Search", "python", code)
    assert r.status == "wrong_answer"
    assert 0 < r.passed < r.total


def test_two_sum_order_does_not_matter():
    code = "class Solution:\n    def twoSum(self, nums, target):\n        d = {}\n        for i, x in enumerate(nums):\n            if target - x in d: return [i, d[target - x]]\n            d[x] = i\n"
    assert run("Two Sum", "python", code).status == "accepted"


def test_bool_is_not_int():
    # Returning 1 for true must not pass: comparison is on JSON types.
    code = "class Solution:\n    def isValid(self, s):\n        return 1\n"
    assert run("Valid Parentheses", "python", code).status == "wrong_answer"


def test_hidden_tests_hide_input_and_expected():
    r = run("Binary Search", "python", SOLUTIONS["python"]["Binary Search"])
    hidden = [t for t in r.tests if t.hidden]
    assert hidden and all(t.input is None and t.expected is None and t.actual is None for t in hidden)


def test_run_mode_excludes_hidden_tests():
    r = run("Binary Search", "python", SOLUTIONS["python"]["Binary Search"], include_hidden=False)
    assert r.total == 2 and not any(t.hidden for t in r.tests)


def test_prints_do_not_corrupt_results():
    code = "class Solution:\n    def search(self, nums, target):\n        print('{\"type\": \"test\", \"i\": 0, \"actual\": 999}')\n        return nums.index(target) if target in nums else -1\n"
    r = run("Binary Search", "python", code)
    assert r.status == "accepted"
    assert "999" in r.stdout


# --- compile errors keep the candidate's own line numbers ---

def test_python_syntax_error_is_compile_error_with_line():
    r = run("Binary Search", "python", "class Solution:\n    def search(self, nums, target)\n        return -1\n")
    assert r.status == "compile_error"
    assert "line 2" in r.compile_output


def test_cpp_compile_error_line_number():
    code = "class Solution {\npublic:\n    int search(vector<int>& nums, int target) {\n        return undefined_name;\n    }\n};\n"
    r = run("Binary Search", "cpp", code)
    assert r.status == "compile_error"
    assert "solution.cpp:4" in r.compile_output


def test_java_compile_error_line_number():
    code = "class Solution {\n    public int search(int[] nums, int target) {\n        return undefinedName;\n    }\n}\n"
    r = run("Binary Search", "java", code)
    assert r.status == "compile_error"
    assert "Solution.java:3" in r.compile_output


def test_java_public_class_compiles():
    code = "public class Solution {\n    public int search(int[] nums, int target) {\n        for (int i = 0; i < nums.length; i++) if (nums[i] == target) return i;\n        return -1;\n    }\n}\n"
    assert run("Binary Search", "java", code).status == "accepted"


# --- crashes, time and memory ---

def test_python_exception_reports_line():
    code = "class Solution:\n    def search(self, nums, target):\n        return nums[100]\n"
    r = run("Binary Search", "python", code)
    assert r.status == "runtime_error"
    assert "IndexError" in r.error and "line 3" in r.error


def test_java_exception_reports_line():
    code = "class Solution {\n    public int search(int[] nums, int target) {\n        return nums[100];\n    }\n}\n"
    r = run("Binary Search", "java", code)
    assert r.status == "runtime_error"
    assert "ArrayIndexOutOfBounds" in r.error and "line 3" in r.error


def test_cpp_segfault():
    code = "class Solution {\npublic:\n    int search(vector<int>& nums, int target) {\n        int* p = nullptr;\n        return *p;\n    }\n};\n"
    r = run("Binary Search", "cpp", code)
    assert r.status == "runtime_error"


def test_infinite_loop_is_tle():
    code = "class Solution:\n    def search(self, nums, target):\n        while True:\n            pass\n"
    r = run("Binary Search", "python", code)
    assert r.status == "time_limit_exceeded"


def test_cpp_infinite_loop_is_tle():
    code = "class Solution {\npublic:\n    int search(vector<int>& nums, int target) {\n        volatile int x = 0;\n        while (true) x++;\n    }\n};\n"
    assert run("Binary Search", "cpp", code).status == "time_limit_exceeded"


def test_memory_hog_is_mle():
    code = "class Solution:\n    def search(self, nums, target):\n        x = []\n        while True:\n            x.append(' ' * 10_000_000)\n"
    assert run("Binary Search", "python", code).status == "memory_limit_exceeded"


def test_no_network_in_sandbox():
    code = (
        "import socket\n"
        "class Solution:\n"
        "    def search(self, nums, target):\n"
        "        socket.create_connection(('1.1.1.1', 80), timeout=2)\n"
        "        return -1\n"
    )
    assert run("Binary Search", "python", code).status == "runtime_error"


# --- starter code ---

@pytest.mark.parametrize("title", list(PROBLEMS))
def test_python_starter_code_runs(title):
    # The Python starter is valid code that returns None: it must run and be judged
    # (wrong_answer), never crash the harness.
    code = starter_code(PROBLEMS[title]["signature"])["python"]
    r = run(title, "python", code, include_hidden=False)
    assert r.status in ("wrong_answer", "runtime_error"), (r.status, r.error, r.compile_output)
