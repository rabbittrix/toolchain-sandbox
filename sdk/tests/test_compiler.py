"""Tests for the compiler wrapper and the on-disk image header."""

from __future__ import annotations

from pathlib import Path

import pytest

from euclyd_sdk.compiler import CompileError, compile_model
from euclyd_sdk.utils import find_tool, project_root, read_header

ROOT = project_root()
BASIC_MODEL = ROOT / "tests" / "regression" / "test_basic.model"
BASIC_EXPECTED = ROOT / "tests" / "regression" / "test_basic.expected"


def test_read_header_fields(tmp_path: Path) -> None:
    name = b"demo"
    payload = struct_header(name, flags=1, symbols=3, ops=2) + name
    path = tmp_path / "demo.bin"
    path.write_bytes(payload)
    header = read_header(path)
    assert header.name == "demo"
    assert header.version == 1
    assert header.flags == 1
    assert header.n_symbols == 3
    assert header.n_ops == 2
    assert header.optimized is True


def test_read_header_rejects_bad_magic(tmp_path: Path) -> None:
    path = tmp_path / "bad.bin"
    path.write_bytes(b"NOPE" + b"\x00" * 12)
    with pytest.raises(ValueError, match="bad magic"):
        read_header(path)


def test_find_tool_uses_env_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "euclyd-compiler.exe"
    executable.write_text("not a real binary", encoding="utf-8")
    monkeypatch.setenv("EUCLYD_COMPILER", str(executable))
    assert find_tool("euclyd-compiler") == executable


def test_find_tool_missing_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EUCLYD_COMPILER", str(tmp_path / "missing.exe"))
    with pytest.raises(FileNotFoundError, match="EUCLYD_COMPILER"):
        find_tool("euclyd-compiler")


def test_compile_matches_golden(compiler_path: Path, tmp_path: Path) -> None:
    output = tmp_path / "test_basic.bin"
    compile_model(BASIC_MODEL, output, compiler=compiler_path)
    assert output.read_bytes() == BASIC_EXPECTED.read_bytes()
    header = read_header(output)
    assert header.name == "test_basic"
    assert header.optimized is False
    assert header.n_symbols == 9
    assert header.n_ops == 5


def test_compile_is_deterministic(compiler_path: Path, tmp_path: Path) -> None:
    first = tmp_path / "a.bin"
    second = tmp_path / "b.bin"
    compile_model(BASIC_MODEL, first, compiler=compiler_path)
    compile_model(BASIC_MODEL, second, compiler=compiler_path)
    assert first.read_bytes() == second.read_bytes()


def test_optimize_shrinks_basic_model(compiler_path: Path, tmp_path: Path) -> None:
    plain = tmp_path / "plain.bin"
    optimized = tmp_path / "opt.bin"
    compile_model(BASIC_MODEL, plain, compiler=compiler_path)
    compile_model(BASIC_MODEL, optimized, optimize=True, compiler=compiler_path)
    plain_header = read_header(plain)
    opt_header = read_header(optimized)
    assert opt_header.optimized is True
    assert opt_header.n_ops == 3
    assert opt_header.n_symbols == 5
    assert opt_header.n_ops < plain_header.n_ops
    assert optimized.stat().st_size < plain.stat().st_size


def test_dump_prints_model_name(compiler_path: Path, tmp_path: Path) -> None:
    output = tmp_path / "dump.bin"
    result = compile_model(BASIC_MODEL, output, dump=True, compiler=compiler_path)
    assert "model test_basic" in result.stdout
    assert "op relu c c" in result.stdout


def test_unknown_symbol_is_a_compile_error(compiler_path: Path, tmp_path: Path) -> None:
    source = tmp_path / "bad.model"
    source.write_text(
        "model bad\ninput a 1\noutput c 1\nadd c a missing\n", encoding="utf-8"
    )
    with pytest.raises(CompileError, match="unknown symbol"):
        compile_model(source, tmp_path / "bad.bin", compiler=compiler_path)


def test_missing_source_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        compile_model(tmp_path / "nope.model", tmp_path / "nope.bin")


def struct_header(name: bytes, flags: int = 0, symbols: int = 0, ops: int = 0) -> bytes:
    import struct

    return struct.pack("<4sHHHHHH", b"ECLD", 1, flags, symbols, ops, len(name), 0)
