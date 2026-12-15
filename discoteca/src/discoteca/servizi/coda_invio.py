"""Coda delle operazioni verso Discogs.

Ogni passo che cambia lo stato su Discogs viene salvato subito in locale, così un
nuovo tentativo riparte dal punto giusto (niente doppie aggiunte o rimozioni).
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass

from discoteca.db.repository import adesso, aggiorna_copia, leggi_copia
from discoteca.fonti.discogs import ErroreDiscogs
from discoteca.modelli import CampiCollezione


def accoda(conn, copia_id: int, tipo: str, dati: dict | None = None) -> int:
    """Accoda un'operazione. Un 'aggiorna_campi' ancora aperto per la stessa copia viene
    riusato; i suoi dati vengono integrati (le chiavi già presenti restano)."""
    if tipo == "aggiorna_campi":
        r = conn.execute(
            """select id, dati_json from operazione_discogs where copia_id=? and tipo='aggiorna_campi'
               and completata_il is null""", (copia_id,)).fetchone()
        if r:
            uniti = {**(dati or {}), **json.loads(r["dati_json"])}
            conn.execute("update operazione_discogs set dati_json=? where id=?", (json.dumps(uniti), r["id"]))
            return r["id"]
    return conn.execute(
        "insert into operazione_discogs(copia_id, tipo, dati_json, creata_il) values (?,?,?,?)",
        (copia_id, tipo, json.dumps(dati or {}), adesso())).lastrowid


@dataclass
class EsitoCoda:
    riuscite: int = 0
    fallite: int = 0


def conta_da_inviare(conn) -> int:
    """Numero di copie con operazioni verso Discogs ancora aperte."""
    return conn.execute(
        "select count(distinct copia_id) from operazione_discogs where completata_il is null").fetchone()[0]


def _release_discogs_id(conn, copia) -> int:
    return conn.execute("select discogs_id from release where id=?", (copia["release_id"],)).fetchone()[0]


def _imposta_campi(client, campi: CampiCollezione, cartella: int, rid: int, inst: int, copia,
                   anche_vuoti: bool) -> None:
    for campo_id, valore in ((campi.supporto, copia["stato_supporto"]),
                             (campi.copertina, copia["stato_copertina"]),
                             (campi.note, copia["note"])):
        if campo_id is None:
            continue
        if valore or anche_vuoti:
            client.imposta_campo(cartella, rid, inst, campo_id, valore or "")


def _aggiungi(conn, client, campi, cartella_predefinita, copia_id) -> None:
    copia = leggi_copia(conn, copia_id)
    rid = _release_discogs_id(conn, copia)
    cartella = copia["discogs_folder_id"] or cartella_predefinita
    inst = copia["discogs_instance_id"]
    if inst is None:
        inst = client.aggiungi_a_collezione(rid, cartella)
        with conn:
            aggiorna_copia(conn, copia_id, {"discogs_instance_id": inst, "discogs_folder_id": cartella})
        copia = leggi_copia(conn, copia_id)
    _imposta_campi(client, campi, cartella, rid, inst, copia, anche_vuoti=False)
    if copia["valutazione"]:
        client.aggiorna_istanza(cartella, rid, inst, valutazione=copia["valutazione"])


def _aggiorna(conn, client, campi, dati, copia_id) -> None:
    copia = leggi_copia(conn, copia_id)
    rid = _release_discogs_id(conn, copia)
    inst = copia["discogs_instance_id"]
    cartella_attuale = dati.get("cartella_precedente", copia["discogs_folder_id"])
    _imposta_campi(client, campi, cartella_attuale, rid, inst, copia, anche_vuoti=True)
    nuova = copia["discogs_folder_id"] if copia["discogs_folder_id"] != cartella_attuale else None
    client.aggiorna_istanza(cartella_attuale, rid, inst, valutazione=copia["valutazione"] or 0,
                            nuova_cartella=nuova)


def _rimuovi(conn, client, copia_id, cartella, release_discogs_id) -> None:
    copia = leggi_copia(conn, copia_id)
    if copia["discogs_instance_id"] is not None:
        try:
            client.rimuovi_istanza(cartella, release_discogs_id, copia["discogs_instance_id"])
        except ErroreDiscogs as e:
            if e.status != 404:  # 404: già rimossa, va bene così
                raise
    with conn:
        aggiorna_copia(conn, copia_id, {"discogs_instance_id": None})


def _esegui(conn, client, campi, cartella_predefinita, op) -> str:
    """Esegue un'operazione; restituisce il nuovo stato_discogs della copia."""
    dati = json.loads(op["dati_json"])
    cid = op["copia_id"]
    if op["tipo"] == "aggiungi":
        _aggiungi(conn, client, campi, cartella_predefinita, cid)
    elif op["tipo"] == "aggiorna_campi":
        _aggiorna(conn, client, campi, dati, cid)
    elif op["tipo"] == "rimuovi":
        copia = leggi_copia(conn, cid)
        release_discogs_id = dati.get("release_discogs_id") or _release_discogs_id(conn, copia)
        _rimuovi(conn, client, cid, copia["discogs_folder_id"], release_discogs_id)
        return "non_su_discogs"
    elif op["tipo"] == "cambia_edizione":
        if op["fase"] == 0:
            _rimuovi(conn, client, cid, dati["vecchia_cartella"], dati["vecchio_release_discogs_id"])
            with conn:
                conn.execute("update operazione_discogs set fase=1 where id=?", (op["id"],))
        _aggiungi(conn, client, campi, dati.get("vecchia_cartella") or cartella_predefinita, cid)
    return "sincronizzato"


# Un solo giro della coda alla volta nel processo: due giri insieme leggerebbero la stessa
# operazione aperta e aggiungerebbero due volte la copia su Discogs.
_un_giro_alla_volta = threading.Lock()


def elabora_coda(conn, client, campi: CampiCollezione, cartella_predefinita: int) -> EsitoCoda:
    with _un_giro_alla_volta:
        return _elabora_coda(conn, client, campi, cartella_predefinita)


def _elabora_coda(conn, client, campi: CampiCollezione, cartella_predefinita: int) -> EsitoCoda:
    esito = EsitoCoda()
    bloccate: set[int] = set()  # copie con un'operazione fallita in questo giro
    operazioni = conn.execute(
        "select * from operazione_discogs where completata_il is null order by id").fetchall()
    for op in operazioni:
        cid = op["copia_id"]
        if cid in bloccate:
            continue
        op = conn.execute("select * from operazione_discogs where id=?", (op["id"],)).fetchone()
        try:
            stato = _esegui(conn, client, campi, cartella_predefinita, op)
        except ErroreDiscogs as e:
            bloccate.add(cid)
            esito.fallite += 1
            with conn:
                conn.execute("update operazione_discogs set tentativi=tentativi+1, ultimo_errore=? where id=?",
                             (str(e), op["id"]))
                aggiorna_copia(conn, cid, {"stato_discogs": "errore", "errore_discogs": str(e)})
            continue
        esito.riuscite += 1
        with conn:
            conn.execute("update operazione_discogs set completata_il=? where id=?", (adesso(), op["id"]))
            aperte = conn.execute("select count(*) from operazione_discogs where copia_id=? and completata_il is null",
                                  (cid,)).fetchone()[0]
            if not aperte:
                aggiorna_copia(conn, cid, {"stato_discogs": stato, "errore_discogs": None})
    return esito
