#!/usr/bin/env python3
"""Compare compiler output for every ``.model`` file with its ``.expected`` image."""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sdk"))

from euclyd_sdk.compiler import CompileError, compile_model  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, help="Path to euclyd-compiler.")
    parser.add_argument(
        "--update",
        action="store_true",
        help="Rewrite .expected files from the current compiler.",
    )
    args = parser.parse_args(argv)
    here = Path(__file__).resolve().parent
    models = sorted(here.glob("*.model"))
    if not models:
        print("FAIL no .model files found", file=sys.stderr)
        return 1
    failed = 0
    for model in models:
        expected = model.with_suffix(".expected")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / f"{model.stem}.bin"
                compile_model(model, output, compiler=args.compiler)
                actual = output.read_bytes()
        except (CompileError, FileNotFoundError) as exc:
            print(f"FAIL {model.name}: {exc}")
            failed += 1
            continue
        if args.update:
            expected.write_bytes(actual)
            print(f"UPDATE {model.name}")
            continue
        if not expected.is_file():
            print(f"FAIL {model.name}: missing {expected.name}")
            failed += 1
            continue
        if actual != expected.read_bytes():
            print(f"FAIL {model.name}: output differs from {expected.name}")
            failed += 1
            continue
        print(f"PASS {model.name}")
    passed = len(models) - failed
    print(f"{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
