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


class RispostaFinta:
    def __init__(self, status=200, dati=None, intestazioni=None, contenuto=b""):
        self.status_code = status
        self._dati = dati
        self.headers = intestazioni or {}
        self.content = contenuto
        self.text = json.dumps(dati) if dati is not None else ""

    def json(self):
        if self._dati is None:
            raise ValueError("nessun JSON")
        return self._dati


class SessioneFinta:
    """Registra le richieste e restituisce le risposte in coda, nell'ordine."""

    def __init__(self, risposte=None):
        self.risposte = list(risposte or [])
        self.richieste = []
        self.headers = {}

    def request(self, metodo, url, **kw):
        self.richieste.append({"metodo": metodo, "url": url, **kw,
                               "headers_sessione": dict(self.headers)})
        if not self.risposte:
            raise AssertionError(f"richiesta inattesa: {metodo} {url}")
        return self.risposte.pop(0)


class Orologio:
    def __init__(self):
        self.t = 1000.0
        self.dormite = []

    def __call__(self):
        return self.t

    def dormi(self, s):
        self.dormite.append(round(s, 3))
        self.t += s
