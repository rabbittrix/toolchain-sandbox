"""Tests for executing compiled images through the runtime wrapper."""

from __future__ import annotations

from pathlib import Path

import pytest

from euclyd_sdk.compiler import compile_model
from euclyd_sdk.runtime import RunError, run_model
from euclyd_sdk.utils import project_root

BASIC_MODEL = project_root() / "tests" / "regression" / "test_basic.model"
EXAMPLE = {"a": [1, 2, 3, 4], "b": [1, 1, 1, 1]}
EXPECTED = [3, 5, 7, 9]


def test_basic_execution(
    compiler_path: Path, runner_path: Path, tmp_path: Path
) -> None:
    image = tmp_path / "basic.bin"
    compile_model(BASIC_MODEL, image, compiler=compiler_path)
    result = run_model(image, EXAMPLE, runner=runner_path)
    assert result.outputs["c"] == EXPECTED


def test_optimized_execution_matches(
    compiler_path: Path, runner_path: Path, tmp_path: Path
) -> None:
    image = tmp_path / "opt.bin"
    compile_model(BASIC_MODEL, image, optimize=True, compiler=compiler_path)
    result = run_model(image, EXAMPLE, runner=runner_path)
    assert result.outputs["c"] == EXPECTED


def test_missing_input_is_zero(
    compiler_path: Path, runner_path: Path, tmp_path: Path
) -> None:
    image = tmp_path / "basic.bin"
    compile_model(BASIC_MODEL, image, compiler=compiler_path)
    result = run_model(image, {"a": [1, 2, 3, 4]}, runner=runner_path)
    assert result.outputs["c"] == [2, 4, 6, 8]


def test_rejects_bad_image(runner_path: Path, tmp_path: Path) -> None:
    image = tmp_path / "bad.bin"
    image.write_bytes(b"this is not an image")
    with pytest.raises(RunError, match="magic"):
        run_model(image, runner=runner_path)


def test_wrong_input_width(
    compiler_path: Path, runner_path: Path, tmp_path: Path
) -> None:
    image = tmp_path / "basic.bin"
    compile_model(BASIC_MODEL, image, compiler=compiler_path)
    with pytest.raises(RunError, match="expects"):
        run_model(image, {"a": [1, 2], "b": [1, 1, 1, 1]}, runner=runner_path)
