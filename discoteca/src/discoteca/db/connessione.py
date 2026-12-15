"""Apertura del database SQLite e applicazione dello schema."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path

VERSIONE_SCHEMA = 1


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
    return conn


def _applica_schema(conn: sqlite3.Connection) -> None:
    sql = resources.files("discoteca.db").joinpath("schema.sql").read_text(encoding="utf-8")
    with conn:
        conn.executescript(sql)
        conn.execute(
            "insert into versione_schema(versione, applicata_il) values (?, ?)",
            (VERSIONE_SCHEMA, datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )
