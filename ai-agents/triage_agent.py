#!/usr/bin/env python3
"""Turn a CI log into a structured diagnosis.

The default engine is a local heuristic. Set ``OPENAI_API_KEY`` or
``OLLAMA_HOST`` and pass ``--engine auto`` to ask a model instead. Logs are
redacted before they leave the machine.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from typing import Any

_SECRET = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|ghp_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]+|"
    r"AKIA[0-9A-Z]{8,}|Bearer\s+\S+)",
    re.IGNORECASE,
)

_FIXES = {
    "lint": [
        "Run black and flake8 on the files named in the log.",
        "Re-run the lint job before pushing again.",
    ],
    "test": [
        "Reproduce the failing node with pytest and the same inputs.",
        "If the mismatch is a golden image, diff the compiler disassembly.",
    ],
    "build": [
        "Read the first compiler or linker error, not the cascade after it.",
        "Reconfigure CMake from a clean build directory if the error is stale.",
    ],
    "package": [
        "Confirm cpack was run from the build tree after a successful install.",
        "On a host without rpmbuild, package TGZ and DEB and skip RPM.",
    ],
    "runtime": [
        "Run tcs-run under a debugger on the image from the failing test.",
        "Validate the image with tcs-compiler --disassemble.",
    ],
    "unknown": [
        "Reproduce the failing command from the last 50 log lines.",
        "Check whether the failure is environmental (missing compiler or package).",
    ],
}


def redact(text: str) -> str:
    """Replace tokens that look like credentials."""

    return _SECRET.sub("[REDACTED]", text)


def analyze_log(text: str) -> dict[str, Any]:
    """Classify a log with the local heuristic and return a diagnosis."""

    cleaned = redact(text)
    category, summary, cause, confidence = _classify(cleaned)
    signals = _signals(cleaned)
    return {
        "summary": summary,
        "category": category,
        "confidence": confidence,
        "root_cause": cause,
        "suggested_fixes": list(_FIXES[category]),
        "signals": signals,
        "engine": "heuristic",
    }


def render_markdown(report: dict[str, Any]) -> str:
    """Render a diagnosis as a pull-request comment."""

    lines = [
        "## AI triage",
        "",
        f"**Category:** {report['category']}",
        f"**Confidence:** {report['confidence']}",
        f"**Engine:** {report['engine']}",
        "",
        str(report["summary"]),
        "",
        "### Root cause",
        str(report["root_cause"]),
        "",
        "### Suggested fixes",
    ]
    for fix in report["suggested_fixes"]:
        lines.append(f"- {fix}")
    if report["signals"]:
        lines.extend(["", "### Signals"])
        for signal in report["signals"][:8]:
            lines.append(f"- `{signal}`")
    return "\n".join(lines) + "\n"


def _classify(text: str) -> tuple[str, str, str, float]:
    lowered = text.lower()
    if _is_lint(text, lowered):
        return (
            "lint",
            "The job failed while checking Python style.",
            "A formatter or linter reported a file that breaks the style rules.",
            0.86,
        )
    if "refusing to cut a release" in lowered:
        return (
            "package",
            "The release gate is still closed.",
            "Build, validation, or the package archive is not ready.",
            0.9,
        )
    if "failed " in lowered or "assertionerror" in lowered or "pytest" in lowered:
        return (
            "test",
            "A test assertion failed.",
            "A regression or SDK check returned a different result than expected.",
            0.8,
        )
    if any(
        token in lowered
        for token in ("undefined reference", "ld returned", "cmake error", "error c")
    ):
        return (
            "build",
            "The C++ build or link step failed.",
            "The compiler or linker stopped on the first diagnostic in the log.",
            0.78,
        )
    if any(token in lowered for token in ("cpack", "dpkg-deb", "rpmbuild")):
        return (
            "package",
            "Packaging failed after the build.",
            "CPack or a package tool rejected the install tree.",
            0.7,
        )
    if "segmentation fault" in lowered or "abort" in lowered:
        return (
            "runtime",
            "A native tool crashed.",
            "The compiler or runtime aborted while processing an image.",
            0.6,
        )
    return (
        "unknown",
        "The log does not match a known failure signature.",
        "No lint, test, link, packaging, or crash pattern was found.",
        0.35,
    )


def _is_lint(text: str, lowered: str) -> bool:
    if "flake8" in lowered or "black " in lowered or "would reformat" in lowered:
        return True
    return bool(re.search(r"\b[EF]\d{3}\b", text))


def _signals(text: str) -> list[str]:
    keys = (
        "FAILED",
        "AssertionError",
        "error:",
        "Error",
        "undefined reference",
        "would reformat",
    )
    found = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and any(key in stripped for key in keys):
            found.append(stripped[:240])
    return found[:12]


def _select_engine(requested: str) -> str:
    if requested != "auto":
        return requested
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("OLLAMA_HOST"):
        return "ollama"
    return "heuristic"


def _ask_model(engine: str, log_text: str) -> dict[str, Any] | None:
    prompt = (
        "You are a release validation engineer. Analyze the CI log and return "
        "one JSON object with keys summary, category, confidence, root_cause, "
        "suggested_fixes, signals. category is one of build, test, lint, "
        "package, runtime, unknown. suggested_fixes and signals are arrays.\n\n"
        + log_text[-16000:]
    )
    try:
        if engine == "openai":
            content = _openai(prompt)
        elif engine == "ollama":
            content = _ollama(prompt)
        else:
            return None
    except (
        urllib.error.URLError,
        TimeoutError,
        KeyError,
        json.JSONDecodeError,
        OSError,
    ):
        return None
    return _parse_model_json(content)


def _openai(prompt: str) -> str:
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    body = json.dumps(
        {
            "model": model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": "Return JSON only."},
                {"role": "user", "content": prompt},
            ],
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return str(payload["choices"][0]["message"]["content"])


def _ollama(prompt: str) -> str:
    host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "llama3.2")
    body = json.dumps(
        {
            "model": model,
            "stream": False,
            "messages": [
                {"role": "system", "content": "Return JSON only."},
                {"role": "user", "content": prompt},
            ],
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        host + "/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return str(payload["message"]["content"])


def _parse_model_json(content: str) -> dict[str, Any] | None:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).strip()
        text = re.sub(r"```$", "", text).strip()
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    required = (
        "summary",
        "category",
        "confidence",
        "root_cause",
        "suggested_fixes",
        "signals",
    )
    if any(key not in payload for key in required):
        return None
    payload["engine"] = "model"
    return payload


def diagnose(text: str, engine: str = "auto") -> dict[str, Any]:
    """Diagnose a log, using a model only when one is configured."""

    selected = _select_engine(engine)
    if selected in {"openai", "ollama"}:
        report = _ask_model(selected, redact(text))
        if report is not None:
            report["engine"] = selected
            return report
    report = analyze_log(text)
    if selected != "heuristic":
        report["summary"] = (
            report["summary"]
            + " Model analysis was unavailable, so this is the local heuristic."
        )
    return report


def _sample_log() -> str:
    return "FAILED sdk/tests/test_runtime.py::test_basic - AssertionError: [1] != [2]\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--log", type=argparse.FileType("r", encoding="utf-8", errors="replace")
    )
    parser.add_argument(
        "--engine", choices=("auto", "heuristic", "openai", "ollama"), default="auto"
    )
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--output", type=argparse.FileType("w", encoding="utf-8"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        report = analyze_log(_sample_log())
        if report["category"] != "test" or report["engine"] != "heuristic":
            print("self-test failed", file=sys.stderr)
            return 2
        print("self-test ok")
        return 0
    text = args.log.read() if args.log is not None else sys.stdin.read()
    report = diagnose(text, engine=args.engine)
    rendered = (
        render_markdown(report)
        if args.format == "markdown"
        else json.dumps(report, indent=2) + "\n"
    )
    if args.output is not None:
        args.output.write(rendered)
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
