"""Shared pytest fixtures for the AI service tests.

No test calls the real Claude model: tests use the fake model client in ``fakes.py``.
"""

import sqlite3
from pathlib import Path

import pytest

from ai.config import DEFAULT_DB_PATH

_real_connect = sqlite3.connect


def _guarded_connect(database, *args, **kwargs):
    """sqlite3.connect that refuses the app's real database."""
    if Path(str(database)).resolve() == DEFAULT_DB_PATH.resolve():
        raise AssertionError("a test opened the real services/ai/data/ai.db; pass a tmp db_path")
    return _real_connect(database, *args, **kwargs)


@pytest.fixture(autouse=True)
def real_database_is_never_opened(monkeypatch):
    """No test may open services/ai/data/ai.db (the live cost log and caches).

    A test that builds the app with default settings would otherwise read and change it.
    """
    monkeypatch.setattr(sqlite3, "connect", _guarded_connect)
