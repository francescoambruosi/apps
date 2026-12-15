import json

from discoteca.db.repository import cerca_copie, inserisci_copia, leggi_copia, salva_release
from discoteca.modelli import CopiaDati, ReleaseDati
from discoteca.servizi.copie import cambia_edizione, elimina_copia, modifica_copia, ripristina_copia


def copia_sincronizzata(db, instance=9000):
    rid = salva_release(db, ReleaseDati(titolo="T", fonte="discogs", discogs_id=111, json_fonte="{}"))
    return inserisci_copia(db, rid, CopiaDati(aggiunto_il="x", discogs_instance_id=instance,
                                              discogs_folder_id=1), "sincronizzato")


def operazioni(db):
    return [(r["tipo"], json.loads(r["dati_json"])) for r in db.execute(
        "select tipo, dati_json from operazione_discogs order by id")]


def test_solo_campi_locali_non_accoda(db):
    cid = copia_sincronizzata(db)
    modifica_copia(db, cid, {"scaffale": "A1", "prezzo_pagato": 12.5})
    assert operazioni(db) == []
    c = leggi_copia(db, cid)
    assert (c["scaffale"], c["stato_discogs"]) == ("A1", "sincronizzato")


def test_campo_condiviso_accoda(db):
    cid = copia_sincronizzata(db)
    modifica_copia(db, cid, {"stato_supporto": "Very Good (VG)"})
    assert operazioni(db) == [("aggiorna_campi", {})]
    assert leggi_copia(db, cid)["stato_discogs"] == "da_inviare"


def test_valore_uguale_non_accoda(db):
    cid = copia_sincronizzata(db)
    modifica_copia(db, cid, {"discogs_folder_id": 1, "note": None})
    assert operazioni(db) == []


def test_cambio_cartella_ricorda_la_precedente(db):
    cid = copia_sincronizzata(db)
    modifica_copia(db, cid, {"discogs_folder_id": 7})
    assert operazioni(db) == [("aggiorna_campi", {"cartella_precedente": 1})]


def test_copia_non_su_discogs_non_accoda(db):
    rid = salva_release(db, ReleaseDati(titolo="Nastro"))
    cid = inserisci_copia(db, rid, CopiaDati(aggiunto_il="x"), "non_su_discogs")
    modifica_copia(db, cid, {"note": "x"})
    assert operazioni(db) == [] and leggi_copia(db, cid)["stato_discogs"] == "non_su_discogs"


def test_elimina_solo_locale_e_ripristina(db):
    cid = copia_sincronizzata(db)
    elimina_copia(db, cid, anche_discogs=False)
    assert operazioni(db) == [] and cerca_copie(db) == []
    ripristina_copia(db, cid)
    assert [r["copia_id"] for r in cerca_copie(db)] == [cid]


def test_elimina_anche_da_discogs(db):
    cid = copia_sincronizzata(db)
    elimina_copia(db, cid, anche_discogs=True)
    assert operazioni(db) == [("rimuovi", {})]
    assert leggi_copia(db, cid)["stato_discogs"] == "da_rimuovere"


def test_cambia_edizione(db):
    cid = copia_sincronizzata(db)
    nuova = ReleaseDati(titolo="Stampa giusta", fonte="discogs", discogs_id=222, json_fonte="{}")
    cambia_edizione(db, cid, nuova)
    c = leggi_copia(db, cid)
    assert db.execute("select discogs_id from release where id=?", (c["release_id"],)).fetchone()[0] == 222
    assert operazioni(db) == [("cambia_edizione", {"vecchio_release_discogs_id": 111, "vecchia_cartella": 1})]
    assert c["stato_discogs"] == "da_inviare"


def test_cambia_edizione_verso_disco_non_su_discogs(db):
    rid = salva_release(db, ReleaseDati(titolo="A"))
    cid = inserisci_copia(db, rid, CopiaDati(aggiunto_il="x"), "non_su_discogs")
    cambia_edizione(db, cid, ReleaseDati(titolo="B", fonte="discogs", discogs_id=333, json_fonte="{}"))
    assert operazioni(db) == [("aggiungi", {})]
    assert leggi_copia(db, cid)["stato_discogs"] == "da_inviare"


def test_cambia_edizione_verso_disco_assente_da_discogs(db):
    cid = copia_sincronizzata(db)
    cambia_edizione(db, cid, ReleaseDati(titolo="Solo MusicBrainz", fonte="musicbrainz", mbid="m"))
    assert operazioni(db) == [("rimuovi", {"release_discogs_id": 111})]
    assert leggi_copia(db, cid)["stato_discogs"] == "da_rimuovere"
