"""Fixtures shared by the SDK unit tests."""

from __future__ import annotations

import pytest

SAMPLE_MODEL = """\
model sample
input a 2
output c 2
const one 1
add c a one
"""


@pytest.fixture
def sample_model() -> str:
    """A two-element model that adds a scalar one."""

    return SAMPLE_MODEL
