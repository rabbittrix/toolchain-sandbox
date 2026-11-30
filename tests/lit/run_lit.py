#!/usr/bin/env python3
"""Lit-style test runner for the TCS sandbox.

LLVM's lit tool is what a real MLIR compiler uses. This runner understands the
same two ideas: a ``# RUN:`` line is a command, and a ``# CHECK:`` line must
appear in that command's output. Substitutions are ``%s`` (the test file),
``%S`` (its directory), and ``%t`` (a temporary image path).
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sdk"))

from tcs_sdk.utils import find_tool  # noqa: E402


def main() -> int:
    tests = sorted(Path(__file__).resolve().parent.glob("*.test"))
    if not tests:
        print("FAIL no .test files found")
        return 1
    failed = 0
    for test in tests:
        ok, log = run_test(test)
        print(("PASS " if ok else "FAIL ") + test.name)
        if not ok:
            print(log.rstrip())
            failed += 1
    print(f"{len(tests) - failed} passed, {failed} failed")
    return 1 if failed else 0


def run_test(path: Path) -> tuple[bool, str]:
    runs: list[str] = []
    checks: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# RUN:"):
            runs.append(line[len("# RUN:") :].strip())
        elif line.startswith("# CHECK:"):
            checks.append(line[len("# CHECK:") :].strip())
    if not runs:
        return False, f"{path.name}: no RUN lines"
    try:
        tools = {
            "tcs-compiler": str(find_tool("tcs-compiler")),
            "tcs-run": str(find_tool("tcs-run")),
        }
    except FileNotFoundError as exc:
        return False, str(exc)
    captured: list[str] = []
    with tempfile.TemporaryDirectory(prefix="tcs-lit-") as tmp:
        temp_image = str(Path(tmp) / "out.bin")
        for run in runs:
            argv = [_expand(part, path, temp_image, tools) for part in run.split()]
            proc = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            captured.append(proc.stdout)
            captured.append(proc.stderr)
            if proc.returncode != 0:
                return False, f"$ {' '.join(argv)}\n" + "".join(captured)
    output = "".join(captured)
    missing = [item for item in checks if item not in output]
    if missing:
        return False, "missing CHECK lines:\n" + "\n".join(missing) + "\n" + output
    return True, output


def _expand(part: str, test: Path, temp_image: str, tools: dict[str, str]) -> str:
    if part in tools:
        return tools[part]
    return (
        part.replace("%s", str(test))
        .replace("%S", str(test.parent))
        .replace("%t", temp_image)
    )


if __name__ == "__main__":
    sys.exit(main())
