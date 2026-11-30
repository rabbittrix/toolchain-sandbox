"""Tests for the developer CLI and the wall-clock profiler."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

from euclyd_cli import cli
from euclyd_sdk.utils import project_root
from profiler import profile_command

BASIC = project_root() / "tests" / "regression" / "test_basic.model"


def test_help() -> None:
    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    for command in ("compile", "run", "profile", "test"):
        assert command in result.output


def test_profile_command_times_a_process() -> None:
    report = profile_command([sys.executable, "-c", "print('ok')"], repeats=2)
    assert report.repeats == 2
    assert len(report.samples_ms) == 2
    assert report.min_ms <= report.mean_ms <= report.max_ms


def test_profile_command_rejects_failure() -> None:
    from euclyd_sdk.utils import ToolError

    with pytest.raises(ToolError):
        profile_command([sys.executable, "-c", "import sys; sys.exit(3)"], repeats=1)


def test_compile_and_run(
    compiler_path: Path, runner_path: Path, tmp_path: Path
) -> None:
    del compiler_path, runner_path
    output = tmp_path / "basic.bin"
    runner = CliRunner()
    compiled = runner.invoke(cli, ["compile", str(BASIC), "-o", str(output)])
    assert compiled.exit_code == 0, compiled.output
    assert output.is_file()
    ran = runner.invoke(
        cli,
        ["run", str(output), "--set", "a=1,2,3,4", "--set", "b=1,1,1,1"],
    )
    assert ran.exit_code == 0, ran.output
    assert "c = 3 5 7 9" in ran.output


def test_profile_reports_json(
    compiler_path: Path, runner_path: Path, tmp_path: Path
) -> None:
    del compiler_path, runner_path
    output = tmp_path / "basic.bin"
    result = CliRunner().invoke(
        cli,
        [
            "profile",
            str(BASIC),
            "-o",
            str(output),
            "--set",
            "a=1,2,3,4",
            "--set",
            "b=1,1,1,1",
            "--repeat",
            "2",
        ],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["run"]["repeats"] == 2
    assert payload["compile"]["mean_ms"] >= 0


def test_regression_command(compiler_path: Path) -> None:
    del compiler_path
    result = CliRunner().invoke(cli, ["test"])
    assert result.exit_code == 0, result.output
