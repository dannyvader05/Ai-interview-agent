"""
Runs untrusted code in a throwaway Docker container. One container per run.

Why Docker-per-run instead of Judge0/Piston: no extra service to host, and every
isolation knob is visible right here in `docker run` flags:

  --network none            no internet: can't exfiltrate or download anything
  --memory / --memory-swap  hard RAM cap; going over gets the process OOM-killed
  --cpus 1, --pids-limit    no hogging the machine, no fork bombs
  --read-only + --tmpfs     the image is immutable; only a small RAM-backed /tmp is writable
  --cap-drop ALL, --user    runs as `nobody` with no Linux capabilities
  --security-opt no-new-privileges   setuid binaries can't escalate

The source file is piped in over stdin (no bind mounts), so the same code works
when the backend itself runs inside a container later.

Inside the container a tiny shell script compiles (if needed), runs with a time
limit, then prints the results file on stdout and the program's own output on
stderr. Exit codes carry the outcome:
  0 ok | 100 compile error | 124 time limit | 137 killed (out of memory) | other = crash
"""
import shlex
import subprocess
import threading
import uuid
from dataclasses import dataclass

from .signature import RESULTS_PATH

LANGUAGES = {
    "python": {
        "image": "python:3.12-slim",
        "compile": None,
        "run": "python3 -I main.py",
        "memory": "256m",
        "time_limit": 5,
    },
    "cpp": {
        "image": "gcc:14",
        "compile": "g++ -std=c++17 -O2 -pipe -o main main.cpp",
        "run": "./main",
        "memory": "256m",
        "time_limit": 3,
    },
    "java": {
        "image": "eclipse-temurin:21-jdk",
        # -J flags tune javac's own JVM; TieredStopAtLevel=1 cuts JVM startup time.
        "compile": "javac -J-Xmx256m -J-XX:TieredStopAtLevel=1 -J-XX:-UsePerfData -d . {file}",
        "run": "java -Xmx256m -Xss64m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -XX:-UsePerfData -cp . Main",
        "memory": "512m",
        "time_limit": 5,
    },
}

COMPILE_TIME_LIMIT = 30  # seconds; g++ with bits/stdc++.h takes ~2-4s
OUTPUT_LIMIT = 20_000    # bytes of program output / compiler errors we keep
EXIT_COMPILE_ERROR = 100
EXIT_TIMEOUT = 124       # what coreutils `timeout` returns
EXIT_KILLED = 137        # 128 + SIGKILL: the kernel OOM killer (or docker kill)

# At most this many sandboxes at once, so a burst of submissions can't swamp the laptop.
_slots = threading.BoundedSemaphore(4)


@dataclass
class SandboxResult:
    exit_code: int
    results_text: str   # contents of the results file (one JSON object per line)
    output: str         # the program's stdout+stderr, or compiler errors on exit 100
    timed_out: bool     # the whole container blew past its wall-clock budget
    infra_error: str | None = None  # Docker itself failed (not the candidate's fault)


def _script(lang: dict, filename: str) -> str:
    q = shlex.quote
    lines = ["cd /tmp", f"cat > {q(filename)}"]
    if lang["compile"]:
        compile_cmd = lang["compile"].format(file=q(filename))
        lines.append(
            f"if ! timeout {COMPILE_TIME_LIMIT} {compile_cmd} > compile.txt 2>&1; then "
            f"head -c {OUTPUT_LIMIT} compile.txt >&2; exit {EXIT_COMPILE_ERROR}; fi"
        )
    # -k 1: if the program ignores SIGTERM, SIGKILL it one second later.
    lines += [
        f"timeout -k 1 {lang['time_limit']} {lang['run']} > output.txt 2>&1",
        "code=$?",
        f"cat {RESULTS_PATH} 2>/dev/null",
        f"head -c {OUTPUT_LIMIT} output.txt >&2",
        "exit $code",
    ]
    return "\n".join(lines)


def run_in_sandbox(language: str, filename: str, source: str) -> SandboxResult:
    lang = LANGUAGES[language]
    name = f"sandbox-{uuid.uuid4().hex[:12]}"
    cmd = [
        "docker", "run", "--rm", "-i",
        "--pull", "never",  # missing image = fast clear error, not a silent 1GB download
        "--name", name,
        "--network", "none",
        "--memory", lang["memory"], "--memory-swap", lang["memory"],
        "--cpus", "1",
        "--pids-limit", "128",
        "--read-only",
        "--tmpfs", "/tmp:rw,exec,nosuid,size=64m",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--user", "65534:65534",  # nobody
        "-e", "HOME=/tmp",
        lang["image"],
        "sh", "-c", _script(lang, filename),
    ]
    # Wall-clock budget for the whole container: compile + run + docker overhead.
    budget = (COMPILE_TIME_LIMIT if lang["compile"] else 0) + lang["time_limit"] + 15

    with _slots:
        try:
            proc = subprocess.run(cmd, input=source, capture_output=True, text=True, timeout=budget)
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True)
            return SandboxResult(EXIT_TIMEOUT, "", "", timed_out=True)
        except FileNotFoundError:
            return SandboxResult(-1, "", "", False, infra_error="Docker CLI not found on the server.")

    # 125 = docker couldn't start the container (image missing...). The CLI exits 1
    # when the daemon is down, so check for its message too.
    if proc.returncode == 125 or (not proc.stdout and _DAEMON_DOWN in proc.stderr.lower()):
        return SandboxResult(proc.returncode, "", "", False, infra_error=_docker_error(proc.stderr))
    return SandboxResult(proc.returncode, proc.stdout, proc.stderr, timed_out=False)


_DAEMON_DOWN = "connect to the docker"  # matches both old and new CLI wording


def _docker_error(stderr: str) -> str:
    if _DAEMON_DOWN in stderr.lower():
        return "Docker is not running on the server."
    if "No such image" in stderr:
        return "Sandbox image missing. Run `python -m executor.setup` in backend/."
    return "Sandbox failed to start: " + stderr.strip()[-300:]
