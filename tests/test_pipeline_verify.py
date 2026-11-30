"""The AI stage accepts a build or package only when the artifact is real."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-agents"))

import pipeline_verify  # noqa: E402


def test_build_requires_the_compiler(tmp_path: Path) -> None:
    rejected = pipeline_verify.verify("build", "Build succeeded.", 0, tmp_path)
    assert rejected["accepted"] is False
    binary = tmp_path / "build" / "bin" / "Release" / "tcs-compiler.exe"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"")
    accepted = pipeline_verify.verify("build", "Build succeeded.", 0, tmp_path)
    assert accepted["accepted"] is True


def test_failed_build_is_diagnosed(tmp_path: Path) -> None:
    log = (
        "LINK : fatal error LNK1104: cannot open file\n"
        "error: undefined reference to 'run'\n"
    )
    result = pipeline_verify.verify("build", log, 1, tmp_path)
    assert result["accepted"] is False
    assert result["category"] == "build"
    assert "Root cause" in result["detail"]


def test_package_requires_an_archive(tmp_path: Path) -> None:
    rejected = pipeline_verify.verify("package", "CPack: Create package", 0, tmp_path)
    assert rejected["accepted"] is False
    archive = tmp_path / "build" / "tcs-toolchain-0.1.0-Windows.tar.gz"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"archive")
    accepted = pipeline_verify.verify("package", "CPack: Create package", 0, tmp_path)
    assert accepted["accepted"] is True
    assert "tcs-toolchain-0.1.0-Windows.tar.gz" in accepted["summary"]


def test_validation_stays_open_until_every_check_passes(tmp_path: Path) -> None:
    pipeline_verify.record_check(tmp_path, "lit", True)
    partial = pipeline_verify.verify("validate", "PASS", 0, tmp_path)
    assert partial["accepted"] is False
    assert partial["partial"] is True
    assert "ctest" in partial["summary"]
    pipeline_verify.record_validation(tmp_path)
    accepted = pipeline_verify.verify("validate", "PASS", 0, tmp_path)
    assert accepted["accepted"] is True


def test_release_requires_the_bundle(tmp_path: Path) -> None:
    rejected = pipeline_verify.verify("release", "Release bundle", 0, tmp_path)
    assert rejected["accepted"] is False
    bundle = tmp_path / "build" / "release" / "v0.1.0"
    bundle.mkdir(parents=True)
    (bundle / "release_notes.md").write_text(
        "# tcs-toolchain v0.1.0\n", encoding="utf-8"
    )
    (bundle / "manifest.json").write_text("{}\n", encoding="utf-8")
    accepted = pipeline_verify.verify("release", "Release bundle", 0, tmp_path)
    assert accepted["accepted"] is True
