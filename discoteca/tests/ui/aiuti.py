"""Aiuti condivisi dai test dell'interfaccia."""
import json
from pathlib import Path

from discoteca.db.repository import inserisci_copia, salva_release
from discoteca.modelli import ArtistaRif, CopiaDati, Formato, Identificativo, ReleaseDati

FIXTURE = Path(__file__).parent.parent / "fixture"


def fixture(nome):
    return json.loads((FIXTURE / nome).read_text(encoding="utf-8"))


def nuova_copia(conn, titolo="Titolo", artista="Artista", formato="CD", stato="sincronizzato",
                discogs_id=None, barcode=None, **campi_copia):
    r = ReleaseDati(titolo=titolo, artisti=[ArtistaRif(artista)], formati=[Formato(formato)],
                    fonte="discogs" if discogs_id else "manuale", discogs_id=discogs_id,
                    json_fonte="{}")
    if barcode:
        r.identificativi.append(Identificativo("Barcode", barcode))
    with conn:
        rid = salva_release(conn, r)
        locali = {k: campi_copia.pop(k) for k in list(campi_copia)
                  if k in ("scaffale", "prezzo_pagato", "valuta", "data_acquisto", "luogo_acquisto")}
        return inserisci_copia(conn, rid, CopiaDati(aggiunto_il="2026-12-15", **campi_copia), stato, locali)
