"""Shared test helpers for the Ingestion service."""

from pathlib import Path

import pytest

from ingestion.store import Store

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_bytes(name: str) -> bytes:
    """Return the raw bytes of a file in tests/fixtures.

    Args:
        name: File name inside tests/fixtures.

    Returns:
        The file's bytes.
    """
    return (FIXTURES / name).read_bytes()


@pytest.fixture
def store(tmp_path) -> Store:
    """Provide an empty Store backed by a temporary SQLite file."""
    return Store(tmp_path / "test.db")
