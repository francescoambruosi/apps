"""Fixture condivise dai test."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from discoteca.db.connessione import apri_database


@pytest.fixture
def db():
    conn = apri_database(":memory:")
    yield conn
    conn.close()
