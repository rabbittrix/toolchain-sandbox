#!/usr/bin/env python3
"""AI check for a build or package stage.

The pipeline runs this after the command you typed. It looks at the exit code,
the log, and the artifact that stage is supposed to leave behind. A green exit
code is not enough: a build must produce ``tcs-compiler``, and a package must
leave a ``tcs-toolchain`` archive in ``build/``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

_AGENTS = Path(__file__).resolve().parent
if str(_AGENTS) not in sys.path:
    sys.path.insert(0, str(_AGENTS))

import triage_agent  # noqa: E402


def compiler_binary(root: Path) -> Path | None:
    """Return the built compiler, or None when this tree has not produced one."""

    names = ("tcs-compiler.exe", "tcs-compiler")
    configs = ("Release", "Debug", "RelWithDebInfo", "MinSizeRel", "")
    for config in configs:
        directory = (
            root / "build" / "bin" / config if config else root / "build" / "bin"
        )
        for name in names:
            path = directory / name
            if path.is_file():
                return path
    return None


def package_archives(root: Path) -> list[Path]:
    """Return CPack archives written into the build directory."""

    build = root / "build"
    if not build.is_dir():
        return []
    found: list[Path] = []
    for pattern in (
        "tcs-toolchain-*.tar.gz",
        "tcs-toolchain-*.deb",
        "tcs-toolchain-*.rpm",
    ):
        found.extend(sorted(build.glob(pattern)))
    return found


def verify(stage: str, log: str, code: int, root: Path) -> dict[str, Any]:
    """Decide whether a pipeline stage is accepted.

    ``code`` is the command's exit code. ``log`` is its combined output.
    """

    if stage == "build":
        binary = compiler_binary(root)
        if code == 0 and binary is not None:
            return _accept(
                stage,
                f"Build accepted. Compiler is at {binary.relative_to(root)}.",
            )
        if code != 0:
            return _reject(stage, log, "The build command failed.")
        return _reject(
            stage,
            log or "build exited 0 but tcs-compiler was not produced",
            "The build command exited 0, but tcs-compiler is not in build/bin.",
        )
    if stage == "package":
        archives = package_archives(root)
        if code == 0 and archives:
            names = ", ".join(path.name for path in archives)
            return _accept(stage, f"Package accepted. Archive: {names}.")
        if code != 0:
            return _reject(stage, log, "The package command failed.")
        return _reject(
            stage,
            log or "cpack exited 0 but no tcs-toolchain archive was produced",
            "The package command exited 0, but no tcs-toolchain archive is in build/.",
        )
    if code == 0:
        return _accept(stage, "Command accepted.")
    return _reject(stage, log, "The command failed.")


def _accept(stage: str, summary: str) -> dict[str, Any]:
    return {"stage": stage, "accepted": True, "summary": summary, "detail": ""}


def _reject(stage: str, log: str, lead: str) -> dict[str, Any]:
    report = triage_agent.analyze_log(log or lead)
    return {
        "stage": stage,
        "accepted": False,
        "summary": f"{lead} {report['summary']}",
        "detail": triage_agent.render_markdown(report).strip(),
        "category": report["category"],
    }


def main(argv: list[str] | None = None) -> int:
    """Check one stage. Exit 0 when the AI accepts it."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage", required=True, choices=("build", "package", "test", "tool")
    )
    parser.add_argument("--log", type=Path, help="captured stdout and stderr")
    parser.add_argument("--code", type=int, help="exit code of the command you typed")
    parser.add_argument("--root", type=Path, default=_AGENTS.parent)
    args = parser.parse_args(argv)
    log = ""
    if args.log is not None:
        log = args.log.read_text(encoding="utf-8", errors="replace")
    code = args.code
    if code is None:
        if args.stage == "build":
            code = 0 if compiler_binary(args.root) else 1
        elif args.stage == "package":
            code = 0 if package_archives(args.root) else 1
        else:
            code = 1
    result = verify(args.stage, log, code, args.root.resolve())
    print(result["summary"])
    if result["detail"]:
        print(result["detail"])
    return 0 if result["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
