"""Export CSV nel formato dell'export della collezione Discogs (riserva per l'invio)."""
from __future__ import annotations

import csv
from pathlib import Path

from discoteca.db.repository import carica_release

COLONNE_DISCOGS = ["Catalog#", "Artist", "Title", "Label", "Format", "Rating", "Released",
                   "release_id", "CollectionFolder", "Date Added", "Collection Media Condition",
                   "Collection Sleeve Condition", "Collection Notes"]


def _formato(r) -> str:
    parti = []
    for f in r.formati:
        parti.append(f.nome)
        parti.extend(f.descrizioni)
    return ", ".join(parti)


def esporta_csv(conn, percorso: Path, solo_non_sincronizzate: bool = True) -> int:
    """Scrive il CSV e restituisce il numero di righe. Esclude copie senza edizione Discogs
    e copie nel cestino."""
    sql = """select c.*, r.id as rid from copia c join release r on r.id=c.release_id
             where r.discogs_id is not null and c.eliminato_il is null"""
    if solo_non_sincronizzate:
        sql += " and c.stato_discogs != 'sincronizzato'"
    righe = conn.execute(sql + " order by c.id").fetchall()
    with Path(percorso).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLONNE_DISCOGS)
        for c in righe:
            r = carica_release(conn, c["rid"])
            w.writerow([
                r.etichette[0].catno if r.etichette else "",
                r.artisti_testo, r.titolo,
                r.etichette[0].nome if r.etichette else "",
                _formato(r),
                c["valutazione"] or "",
                r.anno or "",
                r.discogs_id,
                c["discogs_folder_id"] or "",
                c["aggiunto_il"],
                c["stato_supporto"] or "", c["stato_copertina"] or "", c["note"] or "",
            ])
    return len(righe)
