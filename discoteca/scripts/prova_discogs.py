"""Prova reale contro Discogs: identità, prima pagina della collezione, 3 release.

Uso:  DISCOGS_TOKEN=... python scripts/prova_discogs.py
Le risposte finiscono in tests/fixture/reali/ (esclusa da git: dati personali).
Verifica anche che la mappatura e il salvataggio funzionino sui dati veri.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from discoteca.db.connessione import apri_database
from discoteca.db.repository import cerca_copie, inserisci_copia, salva_release
from discoteca.fonti.discogs import ClientDiscogs
from discoteca.fonti.mappatura import campi_da_json, copia_da_voce_collezione, release_da_discogs


def main() -> int:
    token = os.environ.get("DISCOGS_TOKEN")
    if not token:
        print("Imposta la variabile d'ambiente DISCOGS_TOKEN.")
        return 2
    uscita = Path(__file__).resolve().parent.parent / "tests" / "fixture" / "reali"
    uscita.mkdir(parents=True, exist_ok=True)

    io = ClientDiscogs(token, "").identita()
    utente = io["username"]
    print(f"Token valido per l'utente {utente}")
    c = ClientDiscogs(token, utente)
    campi_json = c.campi_collezione()
    pagina = c.pagina_collezione(1, per_pagina=3)
    (uscita / "campi.json").write_text(json.dumps(campi_json, ensure_ascii=False, indent=1), encoding="utf-8")
    (uscita / "collezione_p1.json").write_text(json.dumps(pagina, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Collezione: {pagina['pagination']['items']} copie")

    campi = campi_da_json(campi_json)
    conn = apri_database(":memory:")
    for voce in pagina["releases"]:
        j = c.release(voce["id"])
        (uscita / f"release_{voce['id']}.json").write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
        with conn:
            rid = salva_release(conn, release_da_discogs(j))
            inserisci_copia(conn, rid, copia_da_voce_collezione(voce, campi), "sincronizzato")
    for r in cerca_copie(conn):
        print(f"  {r['artisti_testo']} — {r['titolo']} ({r['anno']}, {r['formato']})")
    print(f"Risposte salvate in {uscita}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
