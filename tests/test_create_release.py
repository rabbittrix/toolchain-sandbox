"""A release is refused until build, validation, and package have landed."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-agents"))

import create_release  # noqa: E402
import pipeline_verify  # noqa: E402


def _ready_tree(tmp_path: Path) -> None:
    binary = tmp_path / "build" / "bin" / "Release" / "tcs-compiler.exe"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"")
    archive = tmp_path / "build" / "tcs-toolchain-0.1.0-Windows.tar.gz"
    archive.write_bytes(b"archive")


def test_release_is_blocked_until_validation_passes(tmp_path: Path) -> None:
    _ready_tree(tmp_path)
    code = create_release.main(["--version", "v0.1.0", "--root", str(tmp_path)])
    assert code == 1
    assert not (tmp_path / "build" / "release").exists()


def test_a_change_gets_its_own_release_name(tmp_path: Path) -> None:
    _ready_tree(tmp_path)
    pipeline_verify.record_validation(tmp_path)
    code = create_release.main(["--version", "v0.1.0-3f73b72", "--root", str(tmp_path)])
    assert code == 0
    bundle = tmp_path / "build" / "release" / "v0.1.0-3f73b72"
    assert (bundle / "manifest.json").is_file()


def test_release_bundle_lists_the_three_pieces(tmp_path: Path) -> None:
    _ready_tree(tmp_path)
    pipeline_verify.record_validation(tmp_path)
    code = create_release.main(["--version", "v0.1.0", "--root", str(tmp_path)])
    assert code == 0
    bundle = tmp_path / "build" / "release" / "v0.1.0"
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["pieces"] == ["compiler", "runtime-sdk", "devtools"]
    assert (bundle / "release_notes.md").is_file()
    assert (bundle / "tcs-toolchain-0.1.0-Windows.tar.gz").is_file()
