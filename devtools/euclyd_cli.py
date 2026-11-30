#!/usr/bin/env python3
"""Developer CLI for the Euclyd toolchain sandbox."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import click

_ROOT = Path(__file__).resolve().parents[1]
_SDK = _ROOT / "sdk"
if str(_SDK) not in sys.path:
    sys.path.insert(0, str(_SDK))

from euclyd_sdk import __version__, compile_model, run_model  # noqa: E402
from euclyd_sdk.utils import EuclydError, project_root  # noqa: E402
from profiler import profile_model  # noqa: E402


def _fail(exc: Exception) -> None:
    raise click.ClickException(str(exc)) from exc


@click.group()
@click.version_option(__version__, prog_name="euclyd")
def cli() -> None:
    """Compile, run, profile, and test Euclyd models."""


@cli.command("compile")
@click.argument("model", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("-o", "--output", required=True, type=click.Path(path_type=Path))
@click.option("--optimize", is_flag=True, help="Run identity elimination and DCE.")
def compile_cmd(model: Path, output: Path, optimize: bool) -> None:
    """Compile a .model file to a .bin image."""

    try:
        result = compile_model(model, output, optimize=optimize)
    except (EuclydError, FileNotFoundError) as exc:
        _fail(exc)
    click.echo(f"wrote {result.output}")


@cli.command("run")
@click.argument("binary", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--set", "bindings", multiple=True, help="Input binding name=v1,v2,...")
@click.option("--json", "as_json", is_flag=True, help="Print output tensors as JSON.")
def run_cmd(binary: Path, bindings: tuple[str, ...], as_json: bool) -> None:
    """Execute a compiled image."""

    try:
        inputs = _parse_bindings(bindings)
        result = run_model(binary, inputs)
    except (EuclydError, FileNotFoundError, ValueError) as exc:
        _fail(exc)
    if as_json:
        click.echo(json.dumps(result.outputs))
        return
    for name, values in result.outputs.items():
        rendered = " ".join(format(value, ".9g") for value in values)
        click.echo(f"{name} = {rendered}")


@cli.command("profile")
@click.argument("model", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("-o", "--output", type=click.Path(path_type=Path), default=None)
@click.option("--set", "bindings", multiple=True, help="Input binding name=v1,v2,...")
@click.option("--optimize", is_flag=True)
@click.option(
    "--repeat", default=5, show_default=True, type=int, help="Run repetitions."
)
def profile_cmd(
    model: Path,
    output: Path | None,
    bindings: tuple[str, ...],
    optimize: bool,
    repeat: int,
) -> None:
    """Measure compile and run wall time."""

    destination = output or model.with_suffix(".bin")
    try:
        report = profile_model(
            model,
            destination,
            inputs=_parse_bindings(bindings),
            optimize=optimize,
            repeats=repeat,
        )
    except (EuclydError, FileNotFoundError, ValueError) as exc:
        _fail(exc)
    click.echo(json.dumps(report, indent=2))


@cli.command("test")
def test_cmd() -> None:
    """Run the golden regression suite."""

    script = project_root() / "tests" / "regression" / "run_regression.py"
    if not script.is_file():
        _fail(FileNotFoundError(script))
    proc = subprocess.run([sys.executable, str(script)], check=False)
    if proc.returncode != 0:
        raise click.ClickException("regression failed")


def _parse_bindings(bindings: tuple[str, ...]) -> dict[str, list[float]]:
    parsed: dict[str, list[float]] = {}
    for binding in bindings:
        name, separator, raw = binding.partition("=")
        if not separator or not name:
            raise ValueError(f"expected name=v1,v2,... not {binding!r}")
        if name in parsed:
            raise ValueError(f"input '{name}' set more than once")
        if raw == "":
            raise ValueError(f"input '{name}' has no values")
        values: list[float] = []
        for item in raw.split(","):
            if item == "":
                raise ValueError(f"empty value in '{name}'")
            values.append(float(item))
        parsed[name] = values
    return parsed


if __name__ == "__main__":
    cli()
