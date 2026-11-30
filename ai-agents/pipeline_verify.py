#!/usr/bin/env python3
"""AI check for one stage of the release pipeline.

Order is build, validate, package, release. A green exit code is not enough.
A build must produce ``tcs-compiler``. Validation must record ctest, lit,
golden regression, and pytest. A package must leave a ``tcs-toolchain`` archive.
A release must leave notes and a manifest under ``build/release/``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_AGENTS = Path(__file__).resolve().parent
if str(_AGENTS) not in sys.path:
    sys.path.insert(0, str(_AGENTS))

import triage_agent  # noqa: E402

CHECKS = ("ctest", "lit", "regression", "pytest")
_STAGES = ("build", "validate", "package", "release", "tool")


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


def check_of(argv: list[str]) -> str | None:
    """Return which validation check a command is, or None."""

    if not argv:
        return None
    base = Path(argv[0]).name.lower()
    if base.endswith(".exe"):
        base = base[:-4]
    blob = " ".join(argv).replace("\\", "/").lower()
    if base == "ctest":
        return "ctest"
    if "run_lit.py" in blob:
        return "lit"
    if "run_regression.py" in blob or ("tcs_cli.py" in blob and "test" in argv):
        return "regression"
    tokens = blob.split()
    if base == "pytest" or "pytest" in tokens:
        return "pytest"
    return None


def validation_status(root: Path) -> dict[str, bool]:
    """Return which validation checks have passed."""

    path = root / "build" / "validation.json"
    data: dict[str, Any] = {}
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            loaded = {}
        if isinstance(loaded, dict):
            data = loaded
    return {name: bool(data.get(name)) for name in CHECKS}


def missing_checks(root: Path) -> list[str]:
    """Return validation checks that have not passed."""

    status = validation_status(root)
    return [name for name in CHECKS if not status[name]]


def validation_complete(root: Path) -> bool:
    """True when ctest, lit, regression, and pytest have all passed."""

    return not missing_checks(root)


def record_check(root: Path, check: str, ok: bool) -> None:
    """Remember one validation result. A failure clears that check."""

    if check not in CHECKS:
        raise ValueError(check)
    status = validation_status(root)
    status[check] = bool(ok)
    path = root / "build" / "validation.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")


def record_validation(root: Path) -> None:
    """Mark every validation check passed. CI calls this after the suite."""

    for name in CHECKS:
        record_check(root, name, True)


def release_bundle(root: Path) -> Path | None:
    """Return a release directory that has notes and a manifest."""

    release = root / "build" / "release"
    if not release.is_dir():
        return None
    for manifest in sorted(release.glob("*/manifest.json")):
        notes = manifest.parent / "release_notes.md"
        if notes.is_file() and notes.stat().st_size > 0:
            return manifest.parent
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
    if stage == "validate":
        if code != 0:
            return _reject(stage, log, "A validation command failed.")
        missing = missing_checks(root)
        if missing:
            return {
                "stage": stage,
                "accepted": False,
                "partial": True,
                "summary": "Validation still needs " + ", ".join(missing) + ".",
                "detail": "",
            }
        return _accept(
            stage,
            "Validation accepted. ctest, lit, regression, and pytest passed.",
        )
    if stage == "release":
        bundle = release_bundle(root)
        if code == 0 and bundle is not None:
            return _accept(
                stage,
                f"Release accepted. Bundle is at {bundle.relative_to(root)}.",
            )
        if code != 0:
            return _reject(stage, log, "The release command failed.")
        return _reject(
            stage,
            log or "release exited 0 but build/release has no bundle",
            "The release exited 0, but build/release has no notes and manifest.",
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
    parser.add_argument("--stage", choices=_STAGES)
    parser.add_argument("--log", type=Path, help="captured stdout and stderr")
    parser.add_argument("--code", type=int, help="exit code of the command you typed")
    parser.add_argument("--root", type=Path, default=_AGENTS.parent)
    parser.add_argument(
        "--record-validation",
        action="store_true",
        help="Mark ctest, lit, regression, and pytest passed.",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.record_validation:
        record_validation(root)
        print("Validation recorded.")
        return 0
    if not args.stage:
        parser.error("--stage is required unless --record-validation is set")
    log = ""
    if args.log is not None:
        log = args.log.read_text(encoding="utf-8", errors="replace")
    code = args.code
    if code is None:
        if args.stage == "build":
            code = 0 if compiler_binary(root) else 1
        elif args.stage == "package":
            code = 0 if package_archives(root) else 1
        elif args.stage == "validate":
            code = 0 if not missing_checks(root) else 1
        elif args.stage == "release":
            code = 0 if release_bundle(root) else 1
        else:
            code = 1
    result = verify(args.stage, log, code, root)
    print(result["summary"])
    if result["detail"]:
        print(result["detail"])
    return 0 if result["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
