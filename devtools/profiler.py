"""Wall-clock profiler for compiler and runtime invocations."""

from __future__ import annotations

import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

_ROOT = Path(__file__).resolve().parents[1]
_SDK = _ROOT / "sdk"
if str(_SDK) not in sys.path:
    sys.path.insert(0, str(_SDK))

from euclyd_sdk.utils import ToolError, find_tool  # noqa: E402


@dataclass
class ProfileReport:
    """Timing samples for one repeated command."""

    command: list[str]
    repeats: int
    samples_ms: list[float]

    @property
    def min_ms(self) -> float:
        return min(self.samples_ms) if self.samples_ms else 0.0

    @property
    def max_ms(self) -> float:
        return max(self.samples_ms) if self.samples_ms else 0.0

    @property
    def mean_ms(self) -> float:
        if not self.samples_ms:
            return 0.0
        return sum(self.samples_ms) / len(self.samples_ms)

    def to_dict(self) -> dict[str, object]:
        return {
            "command": self.command,
            "repeats": self.repeats,
            "min_ms": self.min_ms,
            "max_ms": self.max_ms,
            "mean_ms": self.mean_ms,
            "samples_ms": self.samples_ms,
        }


def profile_command(argv: Sequence[str], repeats: int = 5) -> ProfileReport:
    """Time ``argv`` ``repeats`` times and return wall-clock milliseconds.

    The measurement includes process startup. A non-zero exit raises
    ``ToolError`` and keeps the samples collected before the failure.
    """

    if repeats < 1:
        raise ValueError("repeats must be >= 1")
    command = [str(part) for part in argv]
    samples: list[float] = []
    for _ in range(repeats):
        started = time.perf_counter()
        proc = subprocess.run(command, capture_output=True, check=False)
        samples.append((time.perf_counter() - started) * 1000.0)
        if proc.returncode != 0:
            stderr = proc.stderr.decode("utf-8", "replace")
            stdout = proc.stdout.decode("utf-8", "replace")
            detail = stderr.strip() or stdout.strip() or f"exit {proc.returncode}"
            raise ToolError(detail, proc.returncode, stdout, stderr)
    return ProfileReport(command=command, repeats=repeats, samples_ms=samples)


def profile_model(
    source: Path,
    output: Path,
    inputs: Mapping[str, Sequence[float]] | None = None,
    optimize: bool = False,
    repeats: int = 5,
    compiler: Path | None = None,
    runner: Path | None = None,
) -> dict[str, object]:
    """Time one compilation and ``repeats`` executions of the resulting image."""

    compiler_path = (
        Path(compiler) if compiler is not None else find_tool("euclyd-compiler")
    )
    runner_path = Path(runner) if runner is not None else find_tool("euclyd-run")
    compile_argv = [str(compiler_path), str(source), "-o", str(output)]
    if optimize:
        compile_argv.append("--optimize")
    compiled = profile_command(compile_argv, repeats=1)
    run_argv = [str(runner_path), str(output), "--json"]
    for name, values in (inputs or {}).items():
        rendered = ",".join(format(float(item), ".9g") for item in values)
        run_argv.extend(["--set", f"{name}={rendered}"])
    ran = profile_command(run_argv, repeats=repeats)
    return {"compile": compiled.to_dict(), "run": ran.to_dict()}
