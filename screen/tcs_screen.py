#!/usr/bin/env python3
"""Practice pipeline for the release and validation process.

You type each command. The order is build, validate, package, release.
Each line is split into arguments and run without a shell. After it finishes,
the AI stage checks the exit code, the log, and the artifact.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sdk"))
sys.path.insert(0, str(ROOT / "ai-agents"))

import pipeline_verify  # noqa: E402
from tcs_sdk.utils import find_tool  # noqa: E402

HOST = "127.0.0.1"
PORT = 8765
_LOCK = threading.Lock()
_STATE = {
    "build": "waiting",
    "validate": "waiting",
    "package": "waiting",
    "release": "waiting",
}
_GATES = ("build", "validate", "package", "release")
_SCRIPTS = ("ai-agents", "tests", "devtools", "packaging", "screen")
_TOOLS = {"cmake", "cpack", "ctest"}
_BINS = {"tcs-compiler", "tcs-run"}


def _name(token: str) -> str:
    name = Path(token).name.lower()
    return name[:-4] if name.endswith(".exe") else name


def _outside(token: str) -> bool:
    if token.startswith("-"):
        return False
    if token.startswith("/") or (len(token) >= 2 and token[1] == ":"):
        return True
    return ".." in Path(token).parts


def parse_command(line: str) -> list[str]:
    """Split one pipeline command. Refuse a shell."""

    text = line.strip()
    if not text:
        raise ValueError("Type a command.")
    if any(ch in text for ch in "&|;<>`$") or "\n" in text:
        raise ValueError("One command at a time. The pipeline does not run a shell.")
    argv = shlex.split(text, posix=os.name != "nt")
    if not argv:
        raise ValueError("Type a command.")
    if any(_outside(token) for token in argv):
        raise ValueError("Use a path inside the repository.")
    return argv


def stage_of(argv: list[str]) -> str:
    """Which pipeline stage a command belongs to."""

    base = _name(argv[0])
    blob = " ".join(argv).replace("\\", "/").lower()
    if "create_release.py" in blob:
        return "release"
    if base == "cpack" or "package.sh" in blob:
        return "package"
    if base == "cmake":
        return "build"
    if pipeline_verify.check_of(argv):
        return "validate"
    return "tool"


def resolve_command(argv: list[str]) -> tuple[list[str], str]:
    """Map a typed command onto an executable inside this checkout."""

    stage = stage_of(argv)
    base = _name(argv[0])
    if base in _TOOLS:
        found = shutil.which(argv[0]) or shutil.which(base)
        if not found:
            raise FileNotFoundError(f"{base} is not on PATH")
        return [found, *argv[1:]], stage
    if base in {"python", "python3"}:
        if len(argv) < 2 or argv[1].startswith("-"):
            raise ValueError(
                "python runs a script in this repository, for example tests/lit/run_lit.py"
            )
        script = (ROOT / argv[1]).resolve()
        if script.suffix != ".py" or not _under_scripts(script):
            raise ValueError("That script is not part of the pipeline.")
        return [sys.executable, str(script), *argv[2:]], stage
    if base == "pytest":
        return [sys.executable, "-m", "pytest", *argv[1:]], stage
    if base in _BINS:
        return [str(find_tool(base)), *argv[1:]], stage
    candidate = (ROOT / argv[0]).resolve()
    if candidate.is_file() and _name(candidate.name) in _BINS and _inside(candidate):
        return [str(candidate), *argv[1:]], stage
    raise ValueError(
        "The pipeline accepts cmake, cpack, ctest, python <script>, pytest, tcs-compiler, and tcs-run."
    )


def _inside(path: Path) -> bool:
    try:
        path.resolve().relative_to(ROOT.resolve())
    except ValueError:
        return False
    return True


def _under_scripts(path: Path) -> bool:
    if not _inside(path):
        return False
    relative = path.resolve().relative_to(ROOT.resolve())
    return bool(relative.parts) and relative.parts[0] in _SCRIPTS


def _pipeline() -> dict[str, str]:
    states = {name: _STATE[name] for name in _GATES}
    if all(states[name] == "accepted" for name in _GATES):
        verify = "accepted"
    elif any(state == "rejected" for state in states.values()):
        verify = "blocked"
    else:
        verify = "waiting"
    states["verify"] = verify
    return states


def run_command(line: str) -> dict[str, object]:
    """Run one typed command, then let the AI stage judge it."""

    argv = parse_command(line)
    resolved, stage = resolve_command(argv)
    (ROOT / "screen" / "work").mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            resolved,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=ROOT,
            check=False,
            timeout=180,
        )
    except subprocess.TimeoutExpired:
        verdict = pipeline_verify.verify(stage, "command timed out after 180s", 1, ROOT)
        return _result(
            line, "The command timed out after 180 seconds.", 1, stage, verdict
        )
    output = ((proc.stdout or "") + (proc.stderr or "")).strip()
    check = pipeline_verify.check_of(argv)
    if stage == "validate" and check:
        pipeline_verify.record_check(ROOT, check, proc.returncode == 0)
    verdict = pipeline_verify.verify(stage, output, proc.returncode, ROOT)
    return _result(line, output, proc.returncode, stage, verdict)


def _result(
    line: str,
    output: str,
    code: int,
    stage: str,
    verdict: dict[str, object],
) -> dict[str, object]:
    with _LOCK:
        if stage in _STATE:
            if verdict.get("partial"):
                _STATE[stage] = "partial"
            else:
                _STATE[stage] = "accepted" if verdict["accepted"] else "rejected"
        pipeline = _pipeline()
    return {
        "command": line,
        "output": output,
        "code": code,
        "ok": code == 0 and bool(verdict["accepted"]),
        "stage": stage,
        "verdict": verdict,
        "pipeline": pipeline,
    }


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TCS pipeline</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin: 0; font: 15px/1.45 "Segoe UI", sans-serif; background: #121418; color: #e7ecf3; }
  header { padding: 20px 24px 0; }
  header h1 { margin: 0 0 4px; font-size: 22px; font-weight: 650; }
  header p { margin: 0; color: #a9b4c4; max-width: 78ch; }
  main { display: grid; grid-template-columns: 380px 1fr; gap: 16px; padding: 16px 24px 28px; }
  section { background: #1b1f27; border: 1px solid #2c3340; border-radius: 10px; padding: 14px; }
  h2 { margin: 0 0 8px; font-size: 14px; letter-spacing: .04em; text-transform: uppercase; color: #8ea0b8; }
  ol { margin: 0; padding-left: 18px; }
  li { margin: 10px 0; }
  code, input, pre { font: 13px/1.45 Consolas, monospace; }
  code { display: block; margin-top: 4px; color: #d6ffe4; white-space: pre-wrap; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0 0; }
  .chip { border: 1px solid #3b4c68; border-radius: 999px; padding: 4px 10px; color: #a9b4c4; }
  .chip.accepted { color: #9be7b5; border-color: #2f6b45; }
  .chip.partial { color: #e7d39a; border-color: #7a6a32; }
  .chip.rejected, .chip.blocked { color: #ffb4b4; border-color: #7a3b3b; }
  #term {
    margin: 0 0 12px; min-height: 58vh; max-height: 70vh; overflow: auto;
    white-space: pre-wrap; word-break: break-word; color: #d6ffe4;
  }
  form { display: flex; gap: 8px; }
  input {
    flex: 1; background: #10141b; color: #e7ecf3; border: 1px solid #3b4c68;
    border-radius: 8px; padding: 8px 10px;
  }
  button {
    background: #243044; color: #e7ecf3; border: 1px solid #3b4c68;
    border-radius: 8px; padding: 8px 12px; cursor: pointer;
  }
  @media (max-width: 860px) { main { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<header>
  <h1>TCS pipeline</h1>
  <p>Type the release process in order: build, validate, package, release. Each command runs as you typed it. The AI stage checks that log and the artifact. The pipeline is accepted only when all four are.</p>
  <div class="chips">
    <span class="chip waiting" id="st-build">build · waiting</span>
    <span class="chip waiting" id="st-validate">validate · waiting</span>
    <span class="chip waiting" id="st-package">package · waiting</span>
    <span class="chip waiting" id="st-release">release · waiting</span>
    <span class="chip waiting" id="st-verify">AI verify · waiting</span>
  </div>
</header>
<main>
  <section>
    <h2>Commands to type</h2>
    <ol>
      <li>Build<code>cmake -S src -B build
cmake --build build --config Release</code></li>
      <li>Validate<code>ctest --test-dir build -C Release --output-on-failure
python tests/lit/run_lit.py
python tests/regression/run_regression.py
pytest -q</code></li>
      <li>Package<code>cpack --config build/CPackConfig.cmake -G TGZ -C Release</code></li>
      <li>Release<code>python ai-agents/create_release.py --version v0.1.0</code></li>
    </ol>
  </section>
  <section>
    <h2>Pipeline</h2>
    <pre id="term">Ready. Type a command below and press Enter.
Nothing runs until you do.</pre>
    <form id="cmdform">
      <input id="cmd" autocomplete="off" spellcheck="false" placeholder="cmake --build build --config Release">
      <button type="submit">Run</button>
    </form>
  </section>
</main>
<script>
const term = document.getElementById("term");
const input = document.getElementById("cmd");
const chips = {
  build: document.getElementById("st-build"),
  validate: document.getElementById("st-validate"),
  package: document.getElementById("st-package"),
  release: document.getElementById("st-release"),
  verify: document.getElementById("st-verify")
};
let fresh = true;
document.getElementById("cmdform").addEventListener("submit", async (event) => {
  event.preventDefault();
  const line = input.value.trim();
  if (!line) return;
  input.value = "";
  input.disabled = true;
  if (fresh) { term.textContent = ""; fresh = false; }
  term.textContent += "$ " + line + "\\nrunning…\\n";
  const response = await fetch("/api/command", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({command: line})
  });
  const payload = await response.json();
  const verdict = payload.verdict;
  term.textContent = term.textContent.replace(/running…\\n$/, "");
  if (!verdict) {
    term.textContent += (payload.error || "The command was not run.") + "\\n\\n";
  } else {
    const text = (payload.output || "").trim();
    term.textContent += (text ? text + "\\n\\n" : "\\n") + "# AI verify (" + payload.stage + ")\\n" + verdict.summary + "\\n";
    if (verdict.detail) term.textContent += "\\n" + verdict.detail + "\\n";
    term.textContent += "\\n";
  }
  term.scrollTop = term.scrollHeight;
  if (payload.pipeline) {
    for (const key of ["build", "validate", "package", "release", "verify"]) {
      const state = payload.pipeline[key];
      const label = key === "verify" ? "AI verify" : key;
      chips[key].textContent = label + " · " + state;
      chips[key].className = "chip " + state;
    }
  }
  input.disabled = false;
  input.focus();
});
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if urlparse(self.path).path not in ("/", "/index.html"):
            self.send_error(404)
            return
        body = PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802
        if urlparse(self.path).path != "/api/command":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
            result = run_command(str(body.get("command", "")))
            status = 200
        except (ValueError, FileNotFoundError) as exc:
            result = {
                "ok": False,
                "error": str(exc),
                "command": "",
                "pipeline": _pipeline(),
            }
            status = 200
        except Exception as exc:  # noqa: BLE001
            result = {"ok": False, "error": str(exc), "command": ""}
            status = 500
        payload = json.dumps(result).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[screen] {self.address_string()} {fmt % args}", flush=True)


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}/"
    print(f"TCS pipeline at {url}", flush=True)
    print(
        "Type build, validate, package, then release. The AI stage checks each one.",
        flush=True,
    )
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
