#!/usr/bin/env python3
"""Build categorized release notes from git history since the previous tag."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SECTIONS = (
    "Breaking changes",
    "Features",
    "Fixes",
    "Performance",
    "Documentation",
    "Tests",
    "Internal",
    "Other",
)


def generate_release_notes(
    repo: Path,
    since: str | None = None,
    version: str | None = None,
) -> str:
    """Return Markdown notes for ``repo``.

    ``since`` is a tag or revision. When omitted, the latest tag is used, and
    if there is no tag the full history is used. Missing git history still
    returns a heading so callers can publish a placeholder.
    """

    label = version or os.environ.get("GITHUB_REF_NAME") or "unreleased"
    if _git(repo, ["rev-parse", "--is-inside-work-tree"]) is None:
        return (
            f"# euclyd-toolchain {label}\n\nGit history is not available in `{repo}`.\n"
        )

    baseline = since
    if baseline is None:
        described = _git(repo, ["describe", "--tags", "--abbrev=0"])
        if described:
            baseline = described.strip()
    log_range = f"{baseline}..HEAD" if baseline else "HEAD"
    raw = _git(repo, ["log", log_range, "--pretty=format:%s%x1f%b%x1e"])
    buckets: dict[str, list[str]] = {name: [] for name in _SECTIONS}
    if raw:
        for record in raw.split("\x1e"):
            record = record.strip()
            if not record:
                continue
            subject, separator, body = record.partition("\x1f")
            subject = subject.strip()
            body = body.strip() if separator else ""
            if not subject:
                continue
            buckets[_bucket(subject, body)].append(subject)

    lines = [f"# euclyd-toolchain {label}", ""]
    if baseline:
        lines.append(f"Changes since `{baseline}`.")
    else:
        lines.append("Changes in the current history (no previous tag).")
    remote = os.environ.get("GITHUB_REPOSITORY")
    if remote and baseline and version:
        lines.append("")
        lines.append(
            f"Compare: https://github.com/{remote}/compare/{baseline}...{version}"
        )
    lines.append("")
    wrote_section = False
    for name in _SECTIONS:
        items = buckets[name]
        if not items:
            continue
        wrote_section = True
        lines.append(f"## {name}")
        lines.append("")
        for item in items:
            lines.append(f"- {item}")
        lines.append("")
    if not wrote_section:
        lines.append("No commits in this range.")
        lines.append("")
    return "\n".join(lines)


def _bucket(subject: str, body: str) -> str:
    combined = f"{subject}\n{body}".lower()
    if "breaking change" in combined or subject.rstrip().endswith("!"):
        return "Breaking changes"
    if re.match(r"^[a-z]+(\([^)]+\))?!:", subject.lower()):
        return "Breaking changes"
    match = re.match(r"^([a-z]+)(\([^)]+\))?!?:", subject.lower())
    kind = match.group(1) if match else ""
    return {
        "feat": "Features",
        "fix": "Fixes",
        "perf": "Performance",
        "docs": "Documentation",
        "doc": "Documentation",
        "test": "Tests",
        "build": "Internal",
        "ci": "Internal",
        "chore": "Internal",
        "refactor": "Internal",
        "style": "Internal",
    }.get(kind, "Other")


def _git(repo: Path, args: list[str]) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "--no-pager", *args],
            cwd=repo,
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
    return proc.stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=_ROOT)
    parser.add_argument("--since", help="Tag or revision to start after.")
    parser.add_argument(
        "--version", help="Version label. Defaults to GITHUB_REF_NAME or 'unreleased'."
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--max-commits", type=int, default=0, help="Accepted for CI smoke calls."
    )
    args = parser.parse_args(argv)
    del args.max_commits
    notes = generate_release_notes(args.repo, since=args.since, version=args.version)
    if args.output is not None:
        args.output.write_text(notes, encoding="utf-8")
    else:
        sys.stdout.write(notes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
