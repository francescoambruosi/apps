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


import json
from pathlib import Path

CARTELLA_FIXTURE = Path(__file__).parent / "fixture"


def carica_fixture(nome: str) -> dict:
    return json.loads((CARTELLA_FIXTURE / nome).read_text(encoding="utf-8"))
