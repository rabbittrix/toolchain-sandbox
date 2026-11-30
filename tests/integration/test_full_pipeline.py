"""End-to-end checks: text model, compiled image, runtime result."""

from __future__ import annotations

from pathlib import Path

import pytest

from euclyd_sdk.compiler import CompileError, compile_model
from euclyd_sdk.runtime import run_model
from euclyd_sdk.utils import BinaryHeader, read_header


def _build(
    tmp_path: Path,
    source: str,
    compiler_path: Path,
    runner_path: Path,
    inputs: dict[str, list[float]],
    optimize: bool = False,
) -> tuple[dict[str, list[float]], BinaryHeader]:
    model = tmp_path / "case.model"
    image = tmp_path / "case.bin"
    model.write_text(source, encoding="utf-8")
    compile_model(model, image, optimize=optimize, compiler=compiler_path)
    result = run_model(image, inputs, runner=runner_path)
    return result.outputs, read_header(image)


def test_documented_example(
    compiler_path: Path, runner_path: Path, tmp_path: Path
) -> None:
    source = (
        Path(__file__).resolve().parents[1] / "regression" / "test_basic.model"
    ).read_text(encoding="utf-8")
    outputs, header = _build(
        tmp_path,
        source,
        compiler_path,
        runner_path,
        {"a": [1, 2, 3, 4], "b": [1, 1, 1, 1]},
    )
    assert outputs["c"] == [3, 5, 7, 9]
    assert header.name == "test_basic"
    assert header.optimized is False


def test_relu_neg_sub_and_sum(
    compiler_path: Path, runner_path: Path, tmp_path: Path
) -> None:
    source = """\
model elem
input x 4
output y 4
output n 4
output d 4
output s 1
relu y x
neg n x
sub d n y
sum s x
"""
    outputs, _header = _build(
        tmp_path,
        source,
        compiler_path,
        runner_path,
        {"x": [-2, -1, 0, 4]},
    )
    assert outputs["y"] == [0, 0, 0, 4]
    assert outputs["n"] == [2, 1, 0, -4]
    assert outputs["d"] == [2, 1, 0, -8]
    assert outputs["s"] == [1]


def test_broadcast_scalar(
    compiler_path: Path, runner_path: Path, tmp_path: Path
) -> None:
    source = """\
model scale
input x 3
output y 3
const two 2
mul y x two
"""
    outputs, _header = _build(
        tmp_path,
        source,
        compiler_path,
        runner_path,
        {"x": [1, 2, 3]},
    )
    assert outputs["y"] == [2, 4, 6]


def test_length_mismatch_fails(compiler_path: Path, tmp_path: Path) -> None:
    source = """\
model bad
input a 2
input b 3
output c 2
add c a b
"""
    model = tmp_path / "bad.model"
    model.write_text(source, encoding="utf-8")
    with pytest.raises(CompileError, match="broadcast"):
        compile_model(model, tmp_path / "bad.bin", compiler=compiler_path)


def test_identity_op_is_removed(
    compiler_path: Path, runner_path: Path, tmp_path: Path
) -> None:
    source = """\
model ident
input a 2
output c 2
const zero 0
add c a zero
add c c zero
"""
    model = tmp_path / "ident.model"
    plain = tmp_path / "plain.bin"
    opt = tmp_path / "opt.bin"
    model.write_text(source, encoding="utf-8")
    compile_model(model, plain, compiler=compiler_path)
    compile_model(model, opt, optimize=True, compiler=compiler_path)
    assert read_header(plain).n_ops == 2
    assert read_header(opt).n_ops == 1
    assert read_header(opt).optimized is True
    inputs = {"a": [4, 5]}
    assert run_model(plain, inputs, runner=runner_path).outputs["c"] == [4, 5]
    assert run_model(opt, inputs, runner=runner_path).outputs["c"] == [4, 5]


def test_duplicate_symbol_fails(compiler_path: Path, tmp_path: Path) -> None:
    source = """\
model bad
input a 1
input a 1
output c 1
add c a a
"""
    model = tmp_path / "dup.model"
    model.write_text(source, encoding="utf-8")
    with pytest.raises(CompileError, match="duplicate"):
        compile_model(model, tmp_path / "dup.bin", compiler=compiler_path)
