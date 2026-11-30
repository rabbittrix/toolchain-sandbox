"""Checks for the release-engineering agents that do not need a network."""

from __future__ import annotations

from pathlib import Path

import release_notes_generator
import test_case_generator
import triage_agent


def test_heuristic_classifies_a_pytest_failure() -> None:
    log = """\
=========================== short test summary info ============================
FAILED sdk/tests/test_runtime.py::test_basic - AssertionError: assert [1] == [2]
"""
    report = triage_agent.analyze_log(log)
    assert report["category"] == "test"
    assert report["engine"] == "heuristic"
    assert report["suggested_fixes"]
    assert any("test_basic" in signal for signal in report["signals"])


def test_heuristic_classifies_a_link_error() -> None:
    log = """\
/usr/bin/ld: runtime.cpp:(.text+0x10): undefined reference to `tcs_version'
collect2: error: ld returned 1 exit status
"""
    report = triage_agent.analyze_log(log)
    assert report["category"] == "build"


def test_heuristic_classifies_a_closed_release_gate() -> None:
    log = (
        "Refusing to cut a release.\n"
        "- Validation still needs ctest, lit, regression, pytest.\n"
    )
    report = triage_agent.analyze_log(log)
    assert report["category"] == "package"
    assert "gate" in report["summary"].lower()


def test_heuristic_classifies_lint() -> None:
    log = "sdk/tcs_sdk/compiler.py:10:1: F401 'os' imported but unused\n"
    report = triage_agent.analyze_log(log)
    assert report["category"] == "lint"


def test_redacts_tokens() -> None:
    raw = "Authorization: Bearer sk-supersecretvalue ghp_abcdefghijklmnopqrst"
    cleaned = triage_agent.redact(raw)
    assert "sk-supersecretvalue" not in cleaned
    assert "ghp_abcdefghijklmnopqrst" not in cleaned
    assert "REDACTED" in cleaned


def test_markdown_report_mentions_the_category() -> None:
    report = triage_agent.analyze_log(
        "E   AssertionError\nFAILED tests/test_x.py::test_y\n"
    )
    text = triage_agent.render_markdown(report)
    assert "test" in text.lower()
    assert "Suggested fixes" in text


def test_release_notes_have_a_heading() -> None:
    notes = release_notes_generator.generate_release_notes(
        Path(__file__).resolve().parents[1]
    )
    assert notes.startswith("# ")


def test_suggestions_mention_compiler_opcodes() -> None:
    root = Path(__file__).resolve().parents[1]
    suggestions = test_case_generator.suggest(root / "src" / "compiler", root / "tests")
    opcodes = {item["opcode"] for item in suggestions if item["opcode"]}
    assert {"add", "relu", "sum"} <= opcodes
    assert any(item["covered"] for item in suggestions)
    assert any(not item["covered"] for item in suggestions)
