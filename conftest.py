"""Repository-wide pytest path setup and toolchain fixtures."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
for extra in (ROOT / "sdk", ROOT / "devtools", ROOT / "ai-agents"):
    entry = str(extra)
    if entry not in sys.path:
        sys.path.insert(0, entry)


@pytest.fixture(scope="session")
def compiler_path() -> Path:
    """Path to the built compiler, or skip when the tree has not been built."""

    from euclyd_sdk.utils import find_tool

    try:
        return find_tool("euclyd-compiler")
    except FileNotFoundError as exc:
        pytest.skip(str(exc))


@pytest.fixture(scope="session")
def runner_path() -> Path:
    """Path to the built runtime driver, or skip when it is absent."""

    from euclyd_sdk.utils import find_tool

    try:
        return find_tool("euclyd-run")
    except FileNotFoundError as exc:
        pytest.skip(str(exc))
