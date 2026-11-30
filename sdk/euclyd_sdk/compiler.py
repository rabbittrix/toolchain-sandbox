"""Python wrapper around the ``euclyd-compiler`` executable."""

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from euclyd_sdk.utils import ToolError, find_tool


class CompileError(ToolError):
    """The compiler rejected a model or could not write its image."""


@dataclass(frozen=True)
class CompileResult:
    """Outcome of a successful compilation."""

    output: Path
    optimized: bool
    elapsed_s: float
    stdout: str
    stderr: str


def compile_model(
    source: Path,
    output: Path,
    optimize: bool = False,
    compiler: Path | None = None,
    dump: bool = False,
) -> CompileResult:
    """Compile ``source`` (a ``.model`` file) to ``output`` (a ``.bin`` image).

    ``optimize`` enables identity elimination and dead-code elimination.
    ``dump`` asks the compiler to print a disassembly on stdout.
    ``compiler`` overrides the executable lookup.
    """

    source_path = Path(source)
    output_path = Path(output)
    if not source_path.is_file():
        raise FileNotFoundError(f"model not found: {source_path}")
    tool = Path(compiler) if compiler is not None else find_tool("euclyd-compiler")
    argv = [str(tool), str(source_path), "-o", str(output_path)]
    if optimize:
        argv.append("--optimize")
    if dump:
        argv.append("--dump")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    proc = subprocess.run(
        argv,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    elapsed = time.perf_counter() - started
    if proc.returncode != 0:
        detail = (
            proc.stderr.strip()
            or proc.stdout.strip()
            or f"compiler exited {proc.returncode}"
        )
        raise CompileError(detail, proc.returncode, proc.stdout, proc.stderr)
    return CompileResult(
        output=output_path,
        optimized=optimize,
        elapsed_s=elapsed,
        stdout=proc.stdout,
        stderr=proc.stderr,
    )
