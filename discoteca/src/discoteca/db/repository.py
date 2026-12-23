"""Tutte le query del catalogo. Unico modulo che scrive SQL.

Le funzioni non fanno commit: la transazione la chiude il chiamante (i servizi).
"""
from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from datetime import datetime, timezone

from discoteca.fonti.codici import normalizza_barcode, varianti_barcode
from discoteca.fonti.crediti import musicisti_da_discogs
from discoteca.modelli import (
    ArtistaRif, CopiaDati, EtichettaRif, Formato, Identificativo, Immagine, ReleaseDati,
    Traccia,
)

COLONNE_COPIA = {
    "release_id", "discogs_instance_id", "discogs_folder_id", "stato_supporto",
    "stato_copertina", "note", "valutazione", "scaffale", "prezzo_pagato", "valuta",
    "data_acquisto", "luogo_acquisto", "aggiunto_il", "stato_discogs", "errore_discogs",
    "eliminato_il",
}
CAMPI_LOCALI = {"scaffale", "prezzo_pagato", "valuta", "data_acquisto", "luogo_acquisto"}


def adesso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _id_artista(conn, a: ArtistaRif) -> int:
    if a.discogs_id:
        r = conn.execute("select id from artista where discogs_id=?", (a.discogs_id,)).fetchone()
    else:
        r = conn.execute("select id from artista where discogs_id is null and nome=?", (a.nome,)).fetchone()
    if r:
        return r[0]
    return conn.execute("insert into artista(discogs_id, nome, nome_ordinamento) values (?,?,?)",
                        (a.discogs_id, a.nome, a.nome.casefold())).lastrowid


def _id_etichetta(conn, e: EtichettaRif) -> int:
    if e.discogs_id:
        r = conn.execute("select id from etichetta where discogs_id=?", (e.discogs_id,)).fetchone()
    else:
        r = conn.execute("select id from etichetta where discogs_id is null and nome=?", (e.nome,)).fetchone()
    if r:
        return r[0]
    return conn.execute("insert into etichetta(discogs_id, nome) values (?,?)",
                        (e.discogs_id, e.nome)).lastrowid


def _testo_ricerca(conn, release_id: int, r: ReleaseDati) -> str:
    note_copie = [x[0] for x in conn.execute(
        "select note from copia where release_id=? and note is not null", (release_id,))]
    parti = [r.artisti_testo, r.titolo, r.note or ""]
    parti += [f"{e.nome} {e.catno}" for e in r.etichette]
    parti += [t.titolo for t in r.tracce]
    parti += note_copie
    return " ".join(p for p in parti if p)


def normalizza_nome(nome: str) -> str:
    """Minuscolo, senza accenti, simboli trasformati in spazi: 'Ed O'Brien' → 'ed o brien'."""
    s = unicodedata.normalize("NFKD", nome or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).casefold()
    return " ".join(re.sub(r"[^\w]+|_", " ", s).split())


def _musicisti_di(r: ReleaseDati) -> list:
    if r.fonte != "discogs" or not r.json_fonte:
        return []
    try:
        return musicisti_da_discogs(json.loads(r.json_fonte))
    except (ValueError, TypeError, AttributeError):
        return []


def _aggiorna_persone(conn, release_id: int, r: ReleaseDati) -> None:
    conn.execute("delete from persona_release where release_id=?", (release_id,))
    righe = [("artista", a.nome, "") for a in r.artisti if a.nome]
    righe += [("musicista", m.nome, ", ".join(m.strumenti)) for m in _musicisti_di(r)]
    conn.executemany(
        "insert into persona_release(release_id, tipo, nome, nome_norm, strumenti) values (?,?,?,?,?)",
        [(release_id, tipo, nome, " " + normalizza_nome(nome), strumenti)
         for tipo, nome, strumenti in righe if normalizza_nome(nome)])


def aggiorna_ricerca(conn, release_id: int) -> None:
    """Ricostruisce la riga di ricerca testuale e le persone di una release."""
    r = carica_release(conn, release_id)
    conn.execute("delete from ricerca_fts where release_id=?", (release_id,))
    conn.execute("insert into ricerca_fts(release_id, testo) values (?,?)",
                 (release_id, _testo_ricerca(conn, release_id, r)))
    _aggiorna_persone(conn, release_id, r)


def ricostruisci_persone(conn) -> int:
    """Ricalcola le persone di tutte le release (dopo l'aggiornamento del database)."""
    ids = [x[0] for x in conn.execute("select id from release order by id")]
    for rid in ids:
        _aggiorna_persone(conn, rid, carica_release(conn, rid))
    return len(ids)


def salva_release(conn: sqlite3.Connection, r: ReleaseDati) -> int:
    """Inserisce o aggiorna (per discogs_id) una release e ne sostituisce le righe figlie."""
    valori = (r.discogs_master_id, r.mbid, r.titolo, r.artisti_testo, r.anno, r.paese,
              r.note, r.fonte, r.json_fonte, adesso())
    rid = release_per_discogs_id(conn, r.discogs_id) if r.discogs_id else None
    vecchie: dict[str, str | None] = {}
    if rid is None:
        rid = conn.execute(
            """insert into release(discogs_master_id, mbid, titolo, artisti_testo, anno, paese,
               note, fonte, json_fonte, aggiornato_il, discogs_id) values (?,?,?,?,?,?,?,?,?,?,?)""",
            valori + (r.discogs_id,)).lastrowid
    else:
        conn.execute(
            """update release set discogs_master_id=?, mbid=?, titolo=?, artisti_testo=?, anno=?,
               paese=?, note=?, fonte=?, json_fonte=?, aggiornato_il=? where id=?""",
            valori + (rid,))
        # L'immagine locale già scaricata va conservata se l'URL non cambia.
        vecchie = {row["url"]: row["percorso_locale"] for row in conn.execute(
            "select url, percorso_locale from immagine where release_id=?", (rid,))}
        for t in ("release_artista", "release_etichetta", "formato", "identificativo",
                  "traccia", "genere", "stile", "immagine", "persona_release"):
            conn.execute(f"delete from {t} where release_id=?", (rid,))

    for i, a in enumerate(r.artisti):
        conn.execute("insert into release_artista values (?,?,?,?,?)",
                     (rid, _id_artista(conn, a), a.ruolo, a.join, i))
    for i, e in enumerate(r.etichette):
        conn.execute("insert into release_etichetta values (?,?,?,?)",
                     (rid, _id_etichetta(conn, e), e.catno, i))
    for i, f in enumerate(r.formati):
        conn.execute("insert into formato values (?,?,?,?,?,?)",
                     (rid, f.nome, f.quantita, ", ".join(f.descrizioni), f.testo, i))
    for idf in r.identificativi:
        norm = normalizza_barcode(idf.valore) if idf.tipo == "Barcode" else idf.valore
        conn.execute("insert into identificativo values (?,?,?,?,?)",
                     (rid, idf.tipo, idf.valore, norm, idf.descrizione))
    for i, t in enumerate(r.tracce):
        conn.execute("insert into traccia values (?,?,?,?,?,?)",
                     (rid, t.posizione, t.titolo, t.durata, t.tipo, i))
    conn.executemany("insert into genere values (?,?)", [(rid, g) for g in r.generi])
    conn.executemany("insert into stile values (?,?)", [(rid, s) for s in r.stili])
    for i, im in enumerate(r.immagini):
        conn.execute("insert into immagine values (?,?,?,?,?,?,?)",
                     (rid, im.tipo, im.url, vecchie.get(im.url), im.larghezza, im.altezza, i))
    aggiorna_ricerca(conn, rid)
    return rid


def release_per_discogs_id(conn, discogs_id: int) -> int | None:
    r = conn.execute("select id from release where discogs_id=?", (discogs_id,)).fetchone()
    return r[0] if r else None


def carica_release(conn, release_id: int) -> ReleaseDati:
    row = conn.execute("select * from release where id=?", (release_id,)).fetchone()
    if row is None:
        raise KeyError(release_id)
    q = lambda sql: conn.execute(sql, (release_id,)).fetchall()  # noqa: E731
    return ReleaseDati(
        titolo=row["titolo"],
        artisti=[ArtistaRif(x["nome"], x["discogs_id"], x["ruolo"], x["join_testo"]) for x in q(
            """select a.nome, a.discogs_id, ra.ruolo, ra.join_testo from release_artista ra
               join artista a on a.id=ra.artista_id where ra.release_id=? order by ra.posizione""")],
        anno=row["anno"], paese=row["paese"], note=row["note"],
        etichette=[EtichettaRif(x["nome"], x["discogs_id"], x["catno"]) for x in q(
            """select e.nome, e.discogs_id, re.catno from release_etichetta re
               join etichetta e on e.id=re.etichetta_id where re.release_id=? order by re.posizione""")],
        formati=[Formato(x["nome"], x["quantita"],
                         [d for d in x["descrizioni"].split(", ") if d], x["testo"]) for x in q(
            "select * from formato where release_id=? order by posizione")],
        identificativi=[Identificativo(x["tipo"], x["valore"], x["descrizione"]) for x in q(
            "select * from identificativo where release_id=? order by rowid")],
        tracce=[Traccia(x["posizione"], x["titolo"], x["durata"], x["tipo"]) for x in q(
            "select * from traccia where release_id=? order by ordine")],
        generi=[x["nome"] for x in q("select nome from genere where release_id=? order by rowid")],
        stili=[x["nome"] for x in q("select nome from stile where release_id=? order by rowid")],
        immagini=[Immagine(x["tipo"], x["url"], x["larghezza"] or 0, x["altezza"] or 0) for x in q(
            "select * from immagine where release_id=? order by posizione")],
        fonte=row["fonte"], json_fonte=row["json_fonte"], discogs_id=row["discogs_id"],
        discogs_master_id=row["discogs_master_id"], mbid=row["mbid"],
    )


def inserisci_copia(conn, release_id: int, c: CopiaDati, stato_discogs: str,
                    locali: dict | None = None) -> int:
    locali = dict(locali or {})
    estranei = set(locali) - CAMPI_LOCALI
    if estranei:
        raise ValueError(f"campi locali sconosciuti: {sorted(estranei)}")
    campi = {
        "release_id": release_id,
        "discogs_instance_id": c.discogs_instance_id,
        "discogs_folder_id": c.discogs_folder_id,
        "stato_supporto": c.stato_supporto,
        "stato_copertina": c.stato_copertina,
        "note": c.note,
        "valutazione": c.valutazione,
        "aggiunto_il": c.aggiunto_il or adesso(),
        "stato_discogs": stato_discogs,
        **locali,
    }
    nomi = ", ".join(campi)
    segnaposto = ", ".join("?" for _ in campi)
    cid = conn.execute(f"insert into copia({nomi}) values ({segnaposto})",
                       tuple(campi.values())).lastrowid
    if c.note:
        aggiorna_ricerca(conn, release_id)
    return cid


def copia_per_instance(conn, instance_id: int) -> int | None:
    r = conn.execute("select id from copia where discogs_instance_id=?", (instance_id,)).fetchone()
    return r[0] if r else None


def aggiorna_copia(conn, copia_id: int, campi: dict) -> None:
    sconosciute = set(campi) - COLONNE_COPIA
    if sconosciute:
        raise ValueError(f"colonne sconosciute: {sorted(sconosciute)}")
    if not campi:
        return
    assegnazioni = ", ".join(f"{k}=?" for k in campi)
    conn.execute(f"update copia set {assegnazioni} where id=?", (*campi.values(), copia_id))
    if "note" in campi or "release_id" in campi:
        aggiorna_ricerca(conn, leggi_copia(conn, copia_id)["release_id"])


def leggi_copia(conn, copia_id: int) -> sqlite3.Row:
    r = conn.execute("select * from copia where id=?", (copia_id,)).fetchone()
    if r is None:
        raise KeyError(copia_id)
    return r


def copie_per_barcode(conn, codice: str) -> list[int]:
    varianti = [v for v in varianti_barcode(codice) if len(v) in (8, 12, 13)]
    if not varianti:
        return []
    segnaposto = ", ".join("?" for _ in varianti)
    return [r[0] for r in conn.execute(
        f"""select distinct c.id from copia c join identificativo i on i.release_id=c.release_id
            where i.tipo='Barcode' and i.valore_norm in ({segnaposto})
              and c.eliminato_il is null order by c.id""", varianti)]


def _query_fts(testo: str) -> str:
    """Ogni parola diventa un prefisso tra virgolette: 'battiato citta' → '"battiato"* "citta"*'."""
    parole = [p.replace('"', "") for p in testo.split()]
    # Le parole senza lettere né cifre non cercano nulla: si scartano.
    return " ".join(f'"{p}"*' for p in parole if any(ch.isalnum() for ch in p))


CAMPI_RICERCA = {"tutto": None, "artista": ("artista",), "musicista": ("artista", "musicista")}


def cerca_copie(conn, testo: str = "", formati: list[str] | None = None,
                stato_discogs: str | None = None, includi_cestino: bool = False,
                limite: int | None = None, cartella_discogs: int | None = None,
                campo: str = "tutto") -> list[sqlite3.Row]:
    """campo: 'tutto' (artista, titolo, brani, etichette, note), 'artista' (solo gli artisti
    del disco) o 'musicista' (chi suona nel disco, artisti compresi). Per artista e musicista
    ogni parola, in qualsiasi ordine, deve essere l'inizio di una parola dello stesso nome."""
    if campo not in CAMPI_RICERCA:
        raise ValueError(f"campo di ricerca sconosciuto: {campo}")
    condizioni, parametri = [], []
    if campo == "tutto":
        fts = _query_fts(testo)
        if fts:
            condizioni.append(
                "c.release_id in (select release_id from ricerca_fts where ricerca_fts match ?)")
            parametri.append(fts)
    else:
        parole = normalizza_nome(testo).split()
        if parole:
            tipi = CAMPI_RICERCA[campo]
            filtro = " and ".join("p.nome_norm like ? escape '\\'" for _ in parole)
            condizioni.append(
                f"""c.release_id in (select p.release_id from persona_release p
                    where p.tipo in ({', '.join('?' for _ in tipi)}) and {filtro})""")
            parametri += list(tipi)
            parametri += ["% " + p.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
                          for p in parole]
    if formati:
        condizioni.append(
            f"c.release_id in (select release_id from formato where nome in ({', '.join('?' for _ in formati)}))")
        parametri += formati
    if stato_discogs:
        condizioni.append("c.stato_discogs = ?")
        parametri.append(stato_discogs)
    if cartella_discogs is not None:
        condizioni.append("c.discogs_folder_id = ?")
        parametri.append(cartella_discogs)
    if not includi_cestino:
        condizioni.append("c.eliminato_il is null")
    where = ("where " + " and ".join(condizioni)) if condizioni else ""
    sql = f"""
        select c.id as copia_id, r.id as release_id, r.artisti_testo, r.titolo, r.anno,
               (select f.nome from formato f where f.release_id=r.id order by f.posizione limit 1) as formato,
               c.scaffale, c.stato_discogs, c.errore_discogs, c.eliminato_il,
               (select i.percorso_locale from immagine i where i.release_id=r.id
                  and i.percorso_locale is not null order by i.posizione limit 1) as percorso_copertina
        from copia c join release r on r.id=c.release_id
        {where}
        order by r.artisti_testo collate nocase, r.titolo collate nocase, c.id"""
    if limite:
        sql += " limit ?"
        parametri.append(limite)
    return conn.execute(sql, parametri).fetchall()


def cartelle_usate(conn) -> list[int]:
    return [r[0] for r in conn.execute(
        """select distinct discogs_folder_id from copia where discogs_folder_id is not null
           and eliminato_il is null order by 1""")]


def release_senza_dettaglio(conn) -> list[int]:
    return [r[0] for r in conn.execute(
        "select discogs_id from release where json_fonte is null and discogs_id is not null order by id")]


def imposta_percorso_immagine(conn, release_id: int, percorso: str) -> None:
    """Associa il file locale all'immagine principale (crea la riga se manca)."""
    r = conn.execute(
        "select rowid from immagine where release_id=? order by (tipo='primary') desc, posizione limit 1",
        (release_id,)).fetchone()
    if r:
        conn.execute("update immagine set percorso_locale=? where rowid=?", (percorso, r[0]))
    else:
        conn.execute("insert into immagine values (?,?,?,?,?,?,?)",
                     (release_id, "primary", "", percorso, None, None, 0))
