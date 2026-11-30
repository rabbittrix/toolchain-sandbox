#!/usr/bin/env python3
"""Cut a local release of the three toolchain pieces.

Refuses to run until the compiler exists, CPack has written an archive, and
validation has recorded ctest, lit, golden regression, and pytest. The result
is ``build/release/<version>/`` with notes, the archives, and a manifest.
Every push publishes this bundle. The version is ``v0.1.0-<commit>``
unless you pass ``--version``.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

_AGENTS = Path(__file__).resolve().parent
_ROOT = _AGENTS.parent
if str(_AGENTS) not in sys.path:
    sys.path.insert(0, str(_AGENTS))

import pipeline_verify  # noqa: E402
import release_notes_generator  # noqa: E402

_PIECES = ("compiler", "runtime-sdk", "devtools")


class ReleaseBlocked(Exception):
    """The tree is not ready to ship."""


def create_release(
    root: Path, version: str | None = None, validated: bool = False
) -> Path:
    """Assemble ``build/release/<version>`` or raise ``ReleaseBlocked``."""

    version = resolve_version(root, version)
    problems: list[str] = []
    if pipeline_verify.compiler_binary(root) is None:
        problems.append(
            "Build the compiler first: cmake --build build --config Release"
        )
    archives = pipeline_verify.package_archives(root)
    if not archives:
        problems.append(
            "Package first: cpack --config build/CPackConfig.cmake -G TGZ -C Release"
        )
    if not validated and not pipeline_verify.validation_complete(root):
        missing = ", ".join(pipeline_verify.missing_checks(root))
        problems.append(f"Validation still needs {missing}.")
    if problems:
        lines = ["Refusing to cut a release.", *("- " + item for item in problems)]
        raise ReleaseBlocked("\n".join(lines))

    destination = root / "build" / "release" / version
    destination.mkdir(parents=True, exist_ok=True)
    notes = release_notes_generator.generate_release_notes(root, version=version)
    (destination / "release_notes.md").write_text(notes, encoding="utf-8", newline="\n")
    copied: list[str] = []
    for archive in archives:
        shutil.copy2(archive, destination / archive.name)
        copied.append(archive.name)
    manifest = {
        "name": "tcs-toolchain",
        "version": version,
        "pieces": list(_PIECES),
        "archives": copied,
        "notes": "release_notes.md",
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return destination


def resolve_version(root: Path, requested: str | None) -> str:
    """Use ``requested``, or ``v0.1.0-<commit>`` from git."""

    if requested:
        if not _version_ok(requested):
            raise ReleaseBlocked(
                "The version must look like v0.1.0 or v0.1.0-<change>."
            )
        return requested
    sha = _short_sha(root)
    if not sha:
        raise ReleaseBlocked(
            "Pass --version. This folder has no git commit to name the release."
        )
    return f"v0.1.0-{sha}"


def _version_ok(version: str) -> bool:
    base, separator, suffix = version.partition("-")
    if separator and not re.fullmatch(r"[A-Za-z0-9._]+", suffix):
        return False
    if not base.startswith("v"):
        return False
    numbers = base[1:].split(".")
    return len(numbers) == 3 and all(part.isdigit() for part in numbers)


def _short_sha(root: Path) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--short=7", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except FileNotFoundError:
        return None
    if proc.returncode != 0:
        return None
    sha = proc.stdout.strip()
    return sha or None


def main(argv: list[str] | None = None) -> int:
    """Assemble one local release. Exit 1 when a gate is still open."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version",
        help="Tag, for example v0.1.0. Defaults to v0.1.0-<commit>.",
    )
    parser.add_argument("--root", type=Path, default=_ROOT)
    parser.add_argument(
        "--validated",
        action="store_true",
        help="Trust the caller. The tag workflow sets this after the suite.",
    )
    args = parser.parse_args(argv)
    try:
        destination = create_release(args.root.resolve(), args.version, args.validated)
    except ReleaseBlocked as exc:
        print(exc)
        return 1
    print(f"Release bundle: {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
