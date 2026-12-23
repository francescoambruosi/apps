"""Apertura del database SQLite e applicazione dello schema."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path

VERSIONE_SCHEMA = 2

# Modifiche di struttura dopo la prima versione: numero → file SQL nella cartella db.
MIGRAZIONI = {2: "migrazione_2.sql"}


def apri_database(percorso: str | Path) -> sqlite3.Connection:
    """Apre (o crea) il database e applica lo schema se manca."""
    conn = sqlite3.connect(str(percorso))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if str(percorso) != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    esiste = conn.execute(
        "select 1 from sqlite_master where type='table' and name='versione_schema'"
    ).fetchone()
    if not esiste:
        _applica_schema(conn)
    else:
        _aggiorna_schema(conn)
    return conn


def _sql(nome: str) -> str:
    return resources.files("discoteca.db").joinpath(nome).read_text(encoding="utf-8")


def _adesso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _applica_schema(conn: sqlite3.Connection) -> None:
    """Database nuovo: schema iniziale più tutte le migrazioni, registrato all'ultima versione."""
    with conn:
        conn.executescript(_sql("schema.sql"))
        for numero in sorted(MIGRAZIONI):
            conn.executescript(_sql(MIGRAZIONI[numero]))
        conn.execute("insert into versione_schema(versione, applicata_il) values (?, ?)",
                     (VERSIONE_SCHEMA, _adesso()))


def _aggiorna_schema(conn: sqlite3.Connection) -> None:
    """Database esistente: applica le migrazioni mancanti, una transazione ciascuna.

    Le migrazioni aggiungono soltanto: nessun dato esistente viene modificato o cancellato.
    """
    from discoteca.db.repository import ricostruisci_persone

    attuale = conn.execute("select max(versione) from versione_schema").fetchone()[0] or 1
    for numero in sorted(n for n in MIGRAZIONI if n > attuale):
        # executescript chiude la transazione aperta: begin esplicito per avere tutto o niente.
        conn.executescript("begin;\n" + _sql(MIGRAZIONI[numero]))
        try:
            if numero == 2:
                ricostruisci_persone(conn)
            conn.execute("insert into versione_schema(versione, applicata_il) values (?, ?)",
                         (numero, _adesso()))
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
