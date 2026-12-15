"""Coda delle operazioni verso Discogs."""
from __future__ import annotations

import json

from discoteca.db.repository import adesso


def accoda(conn, copia_id: int, tipo: str, dati: dict | None = None) -> int:
    """Accoda un'operazione. Un 'aggiorna_campi' ancora aperto per la stessa copia viene riusato."""
    if tipo == "aggiorna_campi":
        r = conn.execute(
            """select id from operazione_discogs where copia_id=? and tipo='aggiorna_campi'
               and completata_il is null""", (copia_id,)).fetchone()
        if r:
            return r[0]
    return conn.execute(
        "insert into operazione_discogs(copia_id, tipo, dati_json, creata_il) values (?,?,?,?)",
        (copia_id, tipo, json.dumps(dati or {}), adesso())).lastrowid
