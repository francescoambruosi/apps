import pytest

from conftest import carica_fixture
from discoteca.db.repository import cerca_copie, release_senza_dettaglio
from discoteca.fonti.discogs import ErroreDiscogs
from discoteca.servizi.import_discogs import importa_collezione


class ClientFinto:
    def __init__(self, immagine_rotta=False, release_rotta=None):
        self.chiamate_release = []
        self.scaricati = []
        self.immagine_rotta = immagine_rotta
        self.release_rotta = release_rotta

    def campi_collezione(self):
        return carica_fixture("discogs_campi.json")

    def pagina_collezione(self, pagina, per_pagina=100):
        return carica_fixture(f"discogs_collezione_pagina{pagina}.json")

    def release(self, rid):
        self.chiamate_release.append(rid)
        if rid == self.release_rotta:
            raise ErroreDiscogs(404, "Release not found.")
        nome = "discogs_release_completa.json" if rid == 1234567 else "discogs_release_minima.json"
        return carica_fixture(nome)

    def scarica(self, url):
        self.scaricati.append(url)
        if self.immagine_rotta:
            raise ErroreDiscogs(404, "immagine")
        return b"img"


def riduttore(dati):
    return b"jpg:" + dati


def importa(db, client, tmp_path, **kw):
    return importa_collezione(db, client, tmp_path, riduttore=riduttore, **kw)


def test_import_completo(db, tmp_path):
    c = ClientFinto()
    avanzamenti = []
    esito = importa(db, c, tmp_path, avanzamento=avanzamenti.append)
    assert esito.copie_nuove == 3 and esito.dettagli_scaricati == 2 and not esito.interrotto
    assert esito.errori == []
    righe = cerca_copie(db)
    assert len(righe) == 3
    assert len({r["release_id"] for r in righe}) == 2           # due esemplari, stessa release
    assert all(r["stato_discogs"] == "sincronizzato" for r in righe)
    assert release_senza_dettaglio(db) == []
    assert c.scaricati == ["https://i.discogs.com/primaria.jpg"]  # la minima non ha immagini
    assert (tmp_path / "copertine").exists()
    assert avanzamenti[-1].fase == "dettagli" and avanzamenti[-1].fatti == avanzamenti[-1].totale == 2
    stato = db.execute("select stato_supporto, note, discogs_folder_id from copia where discogs_instance_id=900001").fetchone()
    assert tuple(stato) == ("Near Mint (NM or M-)", "Prima copia", 1)


def test_interruzione_e_ripresa(db, tmp_path):
    c = ClientFinto()
    esito = importa(db, c, tmp_path, fermati=lambda: len(c.chiamate_release) >= 1)
    assert esito.interrotto and esito.dettagli_scaricati == 1
    esito2 = importa(db, c, tmp_path)
    assert not esito2.interrotto and esito2.copie_nuove == 0 and esito2.dettagli_scaricati == 1
    assert len(c.chiamate_release) == 2


def test_seconda_esecuzione_non_duplica(db, tmp_path):
    importa(db, ClientFinto(), tmp_path)
    esito = importa(db, ClientFinto(), tmp_path)
    assert esito.copie_nuove == 0 and esito.dettagli_scaricati == 0
    assert len(cerca_copie(db)) == 3


def test_immagine_rotta_non_ferma(db, tmp_path):
    esito = importa(db, ClientFinto(immagine_rotta=True), tmp_path)
    assert esito.dettagli_scaricati == 2
    assert len(esito.errori) == 1 and "immagine" in esito.errori[0]
    assert release_senza_dettaglio(db) == []


def test_release_rotta_registrata_e_riprovata(db, tmp_path):
    esito = importa(db, ClientFinto(release_rotta=7654321), tmp_path)
    assert esito.dettagli_scaricati == 1 and "7654321" in esito.errori[0]
    assert release_senza_dettaglio(db) == [7654321]


def test_dati_persistono_su_file(tmp_path):
    from discoteca.db.connessione import apri_database
    p = tmp_path / "d.sqlite"
    conn = apri_database(p)
    c = ClientFinto()
    importa(conn, c, tmp_path, fermati=lambda: len(c.chiamate_release) >= 1)
    conn.close()
    conn = apri_database(p)
    assert len(cerca_copie(conn)) == 3
    assert release_senza_dettaglio(conn) == [7654321]


def test_errore_su_pagina_elenco_non_solleva(db, tmp_path):
    class ClientPaginaRotta(ClientFinto):
        def pagina_collezione(self, pagina, per_pagina=100):
            if pagina == 2:
                raise ErroreDiscogs(429, "Too many requests")
            return super().pagina_collezione(pagina, per_pagina)
    esito = importa(db, ClientPaginaRotta(), tmp_path)
    assert esito.interrotto and esito.copie_nuove == 2
    assert "429" in esito.errori[0]
    esito2 = importa(db, ClientFinto(), tmp_path)        # ripresa: completa senza duplicare
    assert esito2.copie_nuove == 1 and len(cerca_copie(db)) == 3


def test_errore_sui_campi_non_solleva(db, tmp_path):
    class ClientCampiRotti(ClientFinto):
        def campi_collezione(self):
            raise ErroreDiscogs(401, "You must authenticate to access this resource.")
    esito = importa(db, ClientCampiRotti(), tmp_path)
    assert esito.interrotto and "401" in esito.errori[0] and esito.copie_nuove == 0
