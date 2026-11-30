"""Python wrapper around the ``euclyd-run`` executable."""

from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from euclyd_sdk.utils import ToolError, find_tool


class RunError(ToolError):
    """The runtime rejected an image or a set of inputs."""


@dataclass(frozen=True)
class RunResult:
    """Tensors produced by one execution."""

    outputs: dict[str, list[float]]
    elapsed_s: float
    stdout: str
    stderr: str


def _format_value(value: float) -> str:
    return format(float(value), ".9g")


def run_model(
    binary: Path,
    inputs: Mapping[str, Sequence[float]] | None = None,
    runner: Path | None = None,
) -> RunResult:
    """Execute a compiled image and return its outputs.

    ``inputs`` maps input names to float values. Omitted inputs are zeros.
    Each supplied vector must match the length declared in the model.
    ``runner`` overrides the executable lookup.
    """

    binary_path = Path(binary)
    if not binary_path.is_file():
        raise FileNotFoundError(f"image not found: {binary_path}")
    tool = Path(runner) if runner is not None else find_tool("euclyd-run")
    argv = [str(tool), str(binary_path), "--json"]
    for name, values in (inputs or {}).items():
        rendered = ",".join(_format_value(item) for item in values)
        argv.extend(["--set", f"{name}={rendered}"])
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
            or f"runtime exited {proc.returncode}"
        )
        raise RunError(detail, proc.returncode, proc.stdout, proc.stderr)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RunError(
            f"runtime did not return JSON: {proc.stdout!r}",
            proc.returncode,
            proc.stdout,
            proc.stderr,
        ) from exc
    if not isinstance(payload, dict):
        raise RunError(
            "runtime JSON was not an object", proc.returncode, proc.stdout, proc.stderr
        )
    outputs = {
        str(name): [float(item) for item in values] for name, values in payload.items()
    }
    return RunResult(
        outputs=outputs, elapsed_s=elapsed, stdout=proc.stdout, stderr=proc.stderr
    )
