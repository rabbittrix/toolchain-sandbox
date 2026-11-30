#!/usr/bin/env python3
"""Suggest compiler edge cases by comparing opcodes with the tests that mention them."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_OPCODES = ("add", "sub", "mul", "relu", "neg", "sum")

# Gap cases stay "uncovered" until a test file contains the id string.
_GAPS = (
    {
        "id": "write-const",
        "opcode": "",
        "title": "Reject an op that stores into a const symbol",
        "why": "Constants are immutable. The parser should fail before codegen.",
        "snippet": "add two a b",
    },
    {
        "id": "comment-only",
        "opcode": "",
        "title": "Reject a file that never declares a model",
        "why": "A comment-only file must fail with a missing-model error.",
        "snippet": "# nothing here",
    },
    {
        "id": "sum-wide-dest",
        "opcode": "sum",
        "title": "Sum into a destination longer than one element",
        "why": "The tail of the destination must be zero, not leftover data.",
        "snippet": "sum wide x",
    },
)


def suggest(src: Path, tests: Path) -> list[dict[str, object]]:
    """Return opcode coverage plus gap cases that the tests do not name yet."""

    source_text = _read_tree(src, {".cpp", ".hpp", ".h"})
    common = _ROOT / "src" / "common"
    if common.exists():
        source_text += "\n" + _read_tree(common, {".cpp", ".hpp", ".h"})
    test_text = _read_tree(tests, {".py", ".model", ".md"})
    found = [name for name in _OPCODES if _contains_token(name, source_text)]
    rows: list[dict[str, object]] = []
    for name in found:
        rows.append(
            {
                "id": f"opcode-{name}",
                "opcode": name,
                "title": f"Exercise the {name} opcode",
                "why": "The opcode is implemented in the compiler sources.",
                "snippet": name,
                "covered": _contains_token(name, test_text),
            }
        )
    for gap in _GAPS:
        covered = gap["id"] in test_text or gap["snippet"] in test_text
        rows.append({**gap, "covered": covered})
    return rows


def render_markdown(rows: list[dict[str, object]]) -> str:
    lines = ["# Suggested compiler tests", ""]
    for row in rows:
        state = "covered" if row["covered"] else "missing"
        lines.append(f"## {row['title']} ({state})")
        lines.append("")
        lines.append(str(row["why"]))
        lines.append("")
        lines.append("```")
        lines.append(str(row["snippet"]))
        lines.append("```")
        lines.append("")
    missing = sum(1 for row in rows if not row["covered"])
    lines.append(f"{missing} suggestion(s) are not mentioned in the current tests.")
    lines.append("")
    return "\n".join(lines)


def _contains_token(name: str, text: str) -> bool:
    return re.search(rf"\b{re.escape(name)}\b", text) is not None


def _read_tree(root: Path, suffixes: set[str]) -> str:
    if not root.exists():
        return ""
    chunks: list[str] = []
    files = (
        [root]
        if root.is_file()
        else sorted(path for path in root.rglob("*") if path.is_file())
    )
    for path in files:
        if path.suffix.lower() not in suffixes:
            continue
        try:
            chunks.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    return "\n".join(chunks)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, default=_ROOT / "src" / "compiler")
    parser.add_argument("--tests", type=Path, default=_ROOT / "tests")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    rows = suggest(args.src, args.tests)
    if args.format == "json":
        rendered = json.dumps(rows, indent=2) + "\n"
    else:
        rendered = render_markdown(rows)
    if args.output is not None:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
