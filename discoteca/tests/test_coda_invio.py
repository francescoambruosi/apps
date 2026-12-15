import json

import pytest

from discoteca.db.repository import aggiorna_copia, inserisci_copia, leggi_copia, salva_release
from discoteca.fonti.discogs import ErroreDiscogs
from discoteca.modelli import CampiCollezione, CopiaDati, ReleaseDati
from discoteca.servizi.coda_invio import accoda, conta_da_inviare, elabora_coda

CAMPI = CampiCollezione(supporto=1, copertina=2, note=3)


class ClientFinto:
    def __init__(self):
        self.chiamate = []
        self.guasti = {}  # nome metodo -> ErroreDiscogs da sollevare (una volta per elemento in lista)
        self.prossimo_instance = 5000

    def _forse_guasto(self, nome):
        lista = self.guasti.get(nome)
        if lista:
            raise lista.pop(0)

    def aggiungi_a_collezione(self, release_id, cartella_id):
        self.chiamate.append(("aggiungi", release_id, cartella_id))
        self._forse_guasto("aggiungi")
        self.prossimo_instance += 1
        return self.prossimo_instance

    def imposta_campo(self, cartella_id, release_id, instance_id, campo_id, valore):
        self.chiamate.append(("campo", cartella_id, release_id, instance_id, campo_id, valore))
        self._forse_guasto("campo")

    def aggiorna_istanza(self, cartella_id, release_id, instance_id, valutazione=None, nuova_cartella=None):
        self.chiamate.append(("istanza", cartella_id, release_id, instance_id, valutazione, nuova_cartella))

    def rimuovi_istanza(self, cartella_id, release_id, instance_id):
        self.chiamate.append(("rimuovi", cartella_id, release_id, instance_id))
        self._forse_guasto("rimuovi")


def nuova_copia(db, discogs_id=111, stato="da_inviare", **kw):
    rid = salva_release(db, ReleaseDati(titolo="T", fonte="discogs", discogs_id=discogs_id, json_fonte="{}"))
    return inserisci_copia(db, rid, CopiaDati(aggiunto_il="x", **kw), stato)


def test_aggiungi(db):
    cid = nuova_copia(db, stato_supporto="Near Mint (NM or M-)", note="nota", valutazione=4)
    accoda(db, cid, "aggiungi")
    c = ClientFinto()
    esito = elabora_coda(db, c, CAMPI, 1)
    assert (esito.riuscite, esito.fallite) == (1, 0)
    copia = leggi_copia(db, cid)
    assert (copia["stato_discogs"], copia["discogs_instance_id"], copia["discogs_folder_id"]) == ("sincronizzato", 5001, 1)
    assert ("campo", 1, 111, 5001, 1, "Near Mint (NM or M-)") in c.chiamate
    assert ("campo", 1, 111, 5001, 3, "nota") in c.chiamate
    assert not any(x[0] == "campo" and x[4] == 2 for x in c.chiamate)  # copertina non valorizzata
    assert ("istanza", 1, 111, 5001, 4, None) in c.chiamate
    assert conta_da_inviare(db) == 0


def test_errore_poi_riprova(db):
    cid = nuova_copia(db)
    accoda(db, cid, "aggiungi")
    c = ClientFinto()
    c.guasti["aggiungi"] = [ErroreDiscogs(500, "giù")]
    assert elabora_coda(db, c, CAMPI, 1).fallite == 1
    copia = leggi_copia(db, cid)
    assert copia["stato_discogs"] == "errore" and "500" in copia["errore_discogs"]
    assert db.execute("select tentativi from operazione_discogs").fetchone()[0] == 1
    assert conta_da_inviare(db) == 1
    assert elabora_coda(db, c, CAMPI, 1).riuscite == 1
    assert leggi_copia(db, cid)["stato_discogs"] == "sincronizzato"


def test_campo_fallito_non_riaggiunge(db):
    cid = nuova_copia(db, note="n")
    accoda(db, cid, "aggiungi")
    c = ClientFinto()
    c.guasti["campo"] = [ErroreDiscogs(500, "giù")]
    elabora_coda(db, c, CAMPI, 1)
    assert leggi_copia(db, cid)["discogs_instance_id"] == 5001
    elabora_coda(db, c, CAMPI, 1)
    assert [x[0] for x in c.chiamate].count("aggiungi") == 1


def test_cambia_edizione_interrotto(db):
    cid = nuova_copia(db, discogs_id=222, stato="sincronizzato", discogs_instance_id=9000, discogs_folder_id=1)
    accoda(db, cid, "cambia_edizione", {"vecchio_release_discogs_id": 111, "vecchia_cartella": 1})
    c = ClientFinto()
    c.guasti["aggiungi"] = [ErroreDiscogs(500, "giù")]
    elabora_coda(db, c, CAMPI, 1)
    assert [x[0] for x in c.chiamate] == ["rimuovi", "aggiungi"]
    assert c.chiamate[0] == ("rimuovi", 1, 111, 9000)
    assert db.execute("select fase from operazione_discogs").fetchone()[0] == 1
    assert leggi_copia(db, cid)["stato_discogs"] == "errore"
    elabora_coda(db, c, CAMPI, 1)
    assert [x[0] for x in c.chiamate].count("rimuovi") == 1
    assert c.chiamate[2] == ("aggiungi", 222, 1)
    assert leggi_copia(db, cid)["stato_discogs"] == "sincronizzato"


def test_aggiorna_campi_unica_e_cartella(db):
    cid = nuova_copia(db, stato="sincronizzato", discogs_instance_id=9000, discogs_folder_id=1)
    id1 = accoda(db, cid, "aggiorna_campi", {"cartella_precedente": 1})
    aggiorna_copia(db, cid, {"discogs_folder_id": 7, "stato_copertina": "Generic", "valutazione": 3})
    id2 = accoda(db, cid, "aggiorna_campi")
    assert id1 == id2
    c = ClientFinto()
    elabora_coda(db, c, CAMPI, 1)
    assert ("campo", 1, 111, 9000, 2, "Generic") in c.chiamate
    assert ("campo", 1, 111, 9000, 3, "") in c.chiamate    # note vuote: azzerate su Discogs
    assert ("istanza", 1, 111, 9000, 3, 7) in c.chiamate


def test_aggiorna_campi_unisce_dati(db):
    cid = nuova_copia(db, stato="sincronizzato", discogs_instance_id=9000, discogs_folder_id=1)
    accoda(db, cid, "aggiorna_campi")
    accoda(db, cid, "aggiorna_campi", {"cartella_precedente": 1})
    accoda(db, cid, "aggiorna_campi", {"cartella_precedente": 7})
    dati = json.loads(db.execute("select dati_json from operazione_discogs").fetchone()[0])
    assert dati == {"cartella_precedente": 1}


def test_rimuovi_e_404_considerato_fatto(db):
    cid = nuova_copia(db, stato="da_rimuovere", discogs_instance_id=9000, discogs_folder_id=1)
    accoda(db, cid, "rimuovi")
    c = ClientFinto()
    c.guasti["rimuovi"] = [ErroreDiscogs(404, "Instance not found")]
    assert elabora_coda(db, c, CAMPI, 1).riuscite == 1
    copia = leggi_copia(db, cid)
    assert copia["discogs_instance_id"] is None and copia["stato_discogs"] == "non_su_discogs"


def test_operazioni_successive_della_stessa_copia_attendono(db):
    cid = nuova_copia(db)
    accoda(db, cid, "aggiungi")
    accoda(db, cid, "aggiorna_campi")
    c = ClientFinto()
    c.guasti["aggiungi"] = [ErroreDiscogs(500, "giù")]
    esito = elabora_coda(db, c, CAMPI, 1)
    assert (esito.riuscite, esito.fallite) == (0, 1)
    assert [x[0] for x in c.chiamate] == ["aggiungi"]


def test_rimuovi_usa_la_release_indicata_nei_dati(db):
    rid_mb = salva_release(db, ReleaseDati(titolo="Solo MB", fonte="musicbrainz", mbid="m"))
    cid = inserisci_copia(db, rid_mb, CopiaDati(aggiunto_il="x", discogs_instance_id=9000,
                                                discogs_folder_id=1), "da_rimuovere")
    accoda(db, cid, "rimuovi", {"release_discogs_id": 111})
    c = ClientFinto()
    elabora_coda(db, c, CAMPI, 1)
    assert c.chiamate == [("rimuovi", 1, 111, 9000)]


def test_due_giri_contemporanei_non_aggiungono_due_volte(tmp_path):
    # "Salva e nuovo" ripetuto in fretta fa partire più invii insieme: niente doppioni su Discogs.
    import threading
    import time
    from discoteca.db.connessione import apri_database

    percorso = tmp_path / "d.sqlite"
    principale = apri_database(percorso)
    with principale:
        accoda(principale, nuova_copia(principale), "aggiungi")

    class Lento(ClientFinto):
        def aggiungi_a_collezione(self, release_id, cartella_id):
            time.sleep(0.3)
            return super().aggiungi_a_collezione(release_id, cartella_id)

    client = Lento()
    via = threading.Barrier(2)

    def giro():
        conn = apri_database(percorso)
        via.wait()
        elabora_coda(conn, client, CampiCollezione(), 1)
        conn.close()

    thread = [threading.Thread(target=giro) for _ in range(2)]
    for t in thread:
        t.start()
    for t in thread:
        t.join(20)
    assert [c for c in client.chiamate if c[0] == "aggiungi"] == [("aggiungi", 111, 1)]
