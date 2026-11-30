#!/usr/bin/env python3
"""Practice screen for the TCS release drills.

Opens a local page that runs the compiler, the runtime, the lit-style checks,
the golden regression, pytest, and the AI agents. Only those fixed actions can
run. Nothing on the page is passed to a shell.
"""

from __future__ import annotations

import json
import subprocess
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sdk"))

from tcs_sdk.utils import find_tool  # noqa: E402

HOST = "127.0.0.1"
PORT = 8765
WORK = ROOT / "screen" / "work"
SAMPLE_LOG = (
    "FAILED tests/regression/test_basic - AssertionError: golden image differs\n"
    "c = 3 5 7 8\n"
    "expected c = 3 5 7 9\n"
)


def _tool(name: str) -> str:
    return str(find_tool(name))


def _run(argv: list[str], stdin: str = "") -> dict[str, object]:
    proc = subprocess.run(
        argv,
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=ROOT,
        check=False,
    )
    text = (proc.stdout or "") + (proc.stderr or "")
    return {
        "command": " ".join(argv),
        "output": text.strip(),
        "code": proc.returncode,
        "ok": proc.returncode == 0,
    }


def _compile(optimize: bool) -> dict[str, object]:
    WORK.mkdir(parents=True, exist_ok=True)
    image = WORK / ("optimized.bin" if optimize else "plain.bin")
    argv = [
        _tool("tcs-compiler"),
        str(ROOT / "tests" / "regression" / "test_basic.model"),
        "-o",
        str(image),
        "--dump",
    ]
    if optimize:
        argv.append("--optimize")
    return _run(argv)


def _execute() -> dict[str, object]:
    image = WORK / "plain.bin"
    if not image.is_file():
        compiled = _compile(False)
        if not compiled["ok"]:
            return compiled
    return _run(
        [
            _tool("tcs-run"),
            str(image),
            "--set",
            "a=1,2,3,4",
            "--set",
            "b=1,1,1,1",
        ]
    )


def _action(name: str, body: dict[str, object]) -> dict[str, object]:
    python = sys.executable
    if name == "compile":
        return _compile(bool(body.get("optimize")))
    if name == "run":
        return _execute()
    if name == "lit":
        return _run([python, str(ROOT / "tests" / "lit" / "run_lit.py")])
    if name == "regression":
        return _run([python, str(ROOT / "tests" / "regression" / "run_regression.py")])
    if name == "pytest":
        return _run([python, "-m", "pytest", "-q", "--tb=line"])
    if name == "triage":
        log = str(body.get("log") or SAMPLE_LOG)
        return _run(
            [
                python,
                str(ROOT / "ai-agents" / "triage_agent.py"),
                "--format",
                "markdown",
                "--engine",
                "heuristic",
            ],
            stdin=log,
        )
    if name == "notes":
        return _run([python, str(ROOT / "ai-agents" / "release_notes_generator.py")])
    if name == "suggest":
        return _run(
            [
                python,
                str(ROOT / "ai-agents" / "test_case_generator.py"),
                "--src",
                str(ROOT / "src" / "compiler"),
            ]
        )
    if name == "pass":
        steps = [
            ("Compiler", _compile(False)),
            ("Runtime", _execute()),
            ("Lit", _run([python, str(ROOT / "tests" / "lit" / "run_lit.py")])),
            (
                "Regression",
                _run(
                    [python, str(ROOT / "tests" / "regression" / "run_regression.py")]
                ),
            ),
        ]
        blocks = []
        ok = True
        for label, result in steps:
            ok = ok and bool(result["ok"])
            blocks.append(
                f"== {label} ({'ok' if result['ok'] else 'failed'}) ==\n{result['output']}"
            )
        return {
            "command": "compile && run && lit && regression",
            "output": "\n\n".join(blocks),
            "code": 0 if ok else 1,
            "ok": ok,
        }
    raise KeyError(name)


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TCS practice screen</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body {
    margin: 0; font: 15px/1.45 "Segoe UI", sans-serif;
    background: #121418; color: #e7ecf3;
  }
  header { padding: 20px 24px 8px; }
  header h1 { margin: 0 0 4px; font-size: 22px; font-weight: 650; }
  header p { margin: 0; color: #a9b4c4; max-width: 70ch; }
  main { display: grid; grid-template-columns: 340px 1fr; gap: 16px; padding: 16px 24px 28px; }
  section { background: #1b1f27; border: 1px solid #2c3340; border-radius: 10px; padding: 14px; }
  h2 { margin: 0 0 8px; font-size: 14px; letter-spacing: .04em; text-transform: uppercase; color: #8ea0b8; }
  button, textarea { font: inherit; }
  button {
    display: block; width: 100%; text-align: left; margin: 6px 0;
    background: #243044; color: #e7ecf3; border: 1px solid #3b4c68;
    border-radius: 8px; padding: 8px 10px; cursor: pointer;
  }
  button:hover { background: #2d3d56; }
  button strong { display: block; }
  button span { color: #9aabC2; font-size: 12px; }
  textarea {
    width: 100%; min-height: 88px; margin-top: 8px; resize: vertical;
    background: #10141b; color: #d5deea; border: 1px solid #2c3340; border-radius: 8px; padding: 8px;
  }
  #term {
    margin: 0; min-height: 70vh; white-space: pre-wrap; word-break: break-word;
    font: 13px/1.45 Consolas, monospace; color: #d6ffe4;
  }
  .fail { color: #ffb4b4; }
  @media (max-width: 860px) { main { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<header>
  <h1>TCS practice screen</h1>
  <p>Three pieces, then the checks. Compiler, runtime, developer tools. Then lit, golden regression, and a CI log.</p>
</header>
<main>
  <div>
    <section>
      <h2>The three pieces</h2>
      <button data-action="compile"> <strong>1. Compiler</strong><span>tcs-compiler … --dump</span></button>
      <button data-action="compile" data-optimize="1"><strong>1b. Compiler, optimized</strong><span>same model, --optimize</span></button>
      <button data-action="run"><strong>2. Runtime</strong><span>tcs-run … a=1,2,3,4 b=1,1,1,1</span></button>
      <button data-action="suggest"><strong>3. Dev tools — missing tests</strong><span>test_case_generator</span></button>
    </section>
    <section>
      <h2>Checks</h2>
      <button data-action="pass"><strong>Emulate the pass</strong><span>compile, run, lit, regression</span></button>
      <button data-action="lit"><strong>Lit-style tests</strong><span>python tests/lit/run_lit.py</span></button>
      <button data-action="regression"><strong>Golden regression</strong><span>python tests/regression/run_regression.py</span></button>
      <button data-action="pytest"><strong>Pytest</strong><span>SDK, CLI, pipeline, agents</span></button>
    </section>
    <section>
      <h2>AI-native</h2>
      <textarea id="log" spellcheck="false">FAILED tests/regression/test_basic - AssertionError: golden image differs
c = 3 5 7 8
expected c = 3 5 7 9</textarea>
      <button data-action="triage"><strong>Triage this log</strong><span>category, cause, fixes</span></button>
      <button data-action="notes"><strong>Release notes</strong><span>commits since the last tag</span></button>
    </section>
  </div>
  <section>
    <h2>Output</h2>
    <pre id="term">Ready. Start with “Emulate the pass”, or walk the three pieces from the top.</pre>
  </section>
</main>
<script>
const term = document.getElementById("term");
async function run(action, extra) {
  term.textContent = "Running " + action + "…";
  term.className = "";
  const response = await fetch("/api/run", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(Object.assign({action}, extra || {}))
  });
  const payload = await response.json();
  term.textContent = "$ " + (payload.command || action) + "\\n\\n" + (payload.output || payload.error || "");
  term.className = payload.ok ? "" : "fail";
}
document.body.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  const extra = {};
  if (button.dataset.optimize) extra.optimize = true;
  if (button.dataset.action === "triage") extra.log = document.getElementById("log").value;
  run(button.dataset.action, extra);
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
        if urlparse(self.path).path != "/api/run":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
            result = _action(str(body.get("action", "")), body)
            status = 200
        except FileNotFoundError as exc:
            result = {"ok": False, "output": str(exc), "command": "", "code": 127}
            status = 200
        except KeyError:
            result = {"ok": False, "error": "unknown action", "command": ""}
            status = 400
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
        print(f"[screen] {self.address_string()} {fmt % args}")


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}/"
    print(f"TCS practice screen at {url}")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
