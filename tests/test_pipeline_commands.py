"""The pipeline prompt accepts one repository command and refuses a shell."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "screen"))

import tcs_screen  # noqa: E402


def test_shell_operators_are_refused() -> None:
    with pytest.raises(ValueError, match="shell"):
        tcs_screen.parse_command("cmake --build build && cpack")


def test_absolute_paths_are_refused() -> None:
    with pytest.raises(ValueError, match="inside"):
        tcs_screen.parse_command("cmake -S C:/outside -B build")


def test_stages_match_the_command() -> None:
    assert tcs_screen.stage_of(["cmake", "--build", "build"]) == "build"
    assert (
        tcs_screen.stage_of(["cpack", "--config", "build/CPackConfig.cmake"])
        == "package"
    )
    assert tcs_screen.stage_of(["python", "tests/lit/run_lit.py"]) == "validate"
    assert (
        tcs_screen.stage_of(
            ["python", "ai-agents/create_release.py", "--version", "v0.1.0"]
        )
        == "release"
    )
