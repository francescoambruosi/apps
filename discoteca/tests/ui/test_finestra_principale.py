import pytest
from PySide6.QtWidgets import QLabel

from aiuti import DiscogsFinto, MBFinto, a_riposo, attendi, nuova_copia
from discoteca.config import Config
from discoteca.db.repository import leggi_copia
from discoteca.servizi.coda_invio import accoda
from discoteca.ui.finestra_principale import FinestraPrincipale


class Fabbrica:
    def __init__(self):
        self.client = DiscogsFinto()
        self.client.pagina_collezione = lambda pagina, per_pagina=100: {
            "pagination": {"pages": 1, "items": 6119}, "releases": []}
        self.creati = []

    def __call__(self, token, utente):
        self.creati.append((token, utente))
        return self.client


class ImpostazioniFinte:
    aperte = []

    def __init__(self, config, fabbrica_client=None, genitore=None):
        ImpostazioniFinte.aperte.append(config)

    def exec(self):
        return 0


@pytest.fixture
def tre(archivio):
    conn = archivio.connessione()
    return [nuova_copia(conn, "Banana Republic", "Dalla", "Vinyl", discogs_id=1234567),
            nuova_copia(conn, "OK Computer", "Radiohead", "CD"),
            nuova_copia(conn, "Nastro", "Ignoto", "Cassette", stato="non_su_discogs")]


def apri(archivio, config=Config("frambro", "T", 1), fabbrica=None, **attributi):
    classe = type("FinestraDiTest", (FinestraPrincipale,), {
        "classe_impostazioni": ImpostazioniFinte,
        "salva_configurazione": staticmethod(lambda c: None),
        "chiedi_si_no": staticmethod(lambda genitore, testo: False),
        **attributi})
    f = classe(archivio, config, fabbrica_client=fabbrica or Fabbrica(), mb=MBFinto())
    f.show()
    a_riposo()
    return f


def contenuto_scheda(f):
    return " ".join(l.text() for l in f.scheda.findChildren(QLabel))


def test_avvio_senza_token_apre_le_impostazioni(qapp, archivio, tre):
    ImpostazioniFinte.aperte.clear()
    f = apri(archivio, Config())
    assert ImpostazioniFinte.aperte == [Config()]
    f.close()


def test_elenco_e_barra_di_stato(qapp, archivio, tre):
    f = apri(archivio)
    assert f.tabella.model().rowCount() == 3
    assert "3 dischi" in f.stato_dischi.text()
    assert f.stato_coda.isHidden()
    f.close()


def test_selezione_riempie_la_scheda(qapp, archivio, tre):
    f = apri(archivio)
    f.tabella.selectRow(0)
    a_riposo()
    cid = f.copia_selezionata()
    titoli = dict(zip(tre, ("Banana Republic", "OK Computer", "Nastro")))
    assert titoli[cid] in contenuto_scheda(f)
    altri = [t for c, t in titoli.items() if c != cid]
    assert not any(t in contenuto_scheda(f) for t in altri)
    f.close()


def test_filtro_cassetta(qapp, archivio, tre):
    f = apri(archivio)
    f.pannello.casella_formato["Cassette"].setChecked(True)
    assert attendi(lambda: f.tabella.model().rowCount() == 1)
    assert "1 disco" in f.stato_dischi.text()
    f.close()


def test_elimina_cestino_ripristina(qapp, archivio, tre):
    f = apri(archivio, chiedi_eliminazione=staticmethod(lambda genitore, ha_istanza: "locale"))
    f.seleziona(tre[1])
    assert f.copia_selezionata() == tre[1]
    f.scheda.elimina_richiesta.emit(tre[1])
    a_riposo()
    assert f.tabella.model().rowCount() == 2
    f.pannello.cestino.setChecked(True)
    assert attendi(lambda: f.tabella.model().rowCount() == 3)
    f.scheda.ripristina_richiesta.emit(tre[1])
    a_riposo()
    f.pannello.cestino.setChecked(False)
    assert attendi(lambda: f.tabella.model().rowCount() == 3)
    assert leggi_copia(archivio.connessione(), tre[1])["eliminato_il"] is None
    f.close()


def test_elimina_annullato(qapp, archivio, tre):
    f = apri(archivio, chiedi_eliminazione=staticmethod(lambda genitore, ha_istanza: None))
    f.scheda.elimina_richiesta.emit(tre[0])
    a_riposo()
    assert f.tabella.model().rowCount() == 3
    f.close()


def test_ripristina_e_riaggiungi_a_discogs(qapp, archivio, tre):
    fabbrica = Fabbrica()
    f = apri(archivio, fabbrica=fabbrica,
             chiedi_eliminazione=staticmethod(lambda genitore, ha_istanza: "locale"),
             chiedi_si_no=staticmethod(lambda genitore, testo: "riaggiungerla" in testo))
    conn = archivio.connessione()
    from discoteca.db.repository import aggiorna_copia
    with conn:
        aggiorna_copia(conn, tre[0], {"stato_discogs": "non_su_discogs"})
    f.scheda.elimina_richiesta.emit(tre[0])
    a_riposo()
    f.scheda.ripristina_richiesta.emit(tre[0])
    assert attendi(lambda: leggi_copia(conn, tre[0])["stato_discogs"] == "sincronizzato")
    assert fabbrica.client.aggiunte == [(1234567, 1)]
    f.close()


def test_esporta_csv(qapp, archivio, tre, tmp_path):
    destinazione = tmp_path / "per_discogs.csv"
    f = apri(archivio, scegli_file_salvataggio=staticmethod(lambda genitore: str(destinazione)))
    f.azione_esporta.trigger()
    assert destinazione.read_text(encoding="utf-8").startswith("Catalog#,Artist,Title")
    f.close()


def test_coda_e_invia_ora(qapp, archivio, tre):
    fabbrica = Fabbrica()
    f = apri(archivio, fabbrica=fabbrica)
    conn = archivio.connessione()
    from discoteca.db.repository import aggiorna_copia
    with conn:
        aggiorna_copia(conn, tre[0], {"stato_discogs": "da_inviare"})
        accoda(conn, tre[0], "aggiungi")
    f.ricarica()
    assert "1 da inviare a Discogs" in f.stato_coda.text() and not f.stato_coda.isHidden()
    f.stato_coda.click()
    assert attendi(lambda: f.tabella.model().rowCount() == 1)   # filtro "Da inviare"
    f.azione_invia.trigger()
    assert attendi(lambda: f.stato_coda.isHidden())
    assert fabbrica.client.aggiunte == [(1234567, 1)]
    f.close()


def test_coda_inviata_all_avvio(qapp, archivio, tre):
    conn = archivio.connessione()
    from discoteca.db.repository import aggiorna_copia
    with conn:
        aggiorna_copia(conn, tre[0], {"stato_discogs": "da_inviare"})
        accoda(conn, tre[0], "aggiungi")
    fabbrica = Fabbrica()
    f = apri(archivio, fabbrica=fabbrica)
    assert attendi(lambda: fabbrica.client.aggiunte == [(1234567, 1)])
    assert attendi(lambda: f.stato_coda.isHidden())
    f.close()


def test_collezione_vuota_propone_import(qapp, archivio):
    domande = []
    f = apri(archivio, chiedi_si_no=staticmethod(lambda genitore, testo: domande.append(testo) or False))
    assert attendi(lambda: domande)
    assert "La collezione locale è vuota" in domande[0] and "6119" in domande[0]
    f.close()


def test_selezione_mantenuta_dopo_ricarica(qapp, archivio, tre):
    f = apri(archivio)
    f.seleziona(tre[2])
    f.ricarica()
    assert f.copia_selezionata() == tre[2]
    f.close()


def nuovo_disco_finto(emetti):
    from PySide6.QtCore import QObject, Signal

    class Finta(QObject):
        edizione_scelta = Signal(object)
        disco_salvato = Signal(int)
        coda_elaborata = Signal(object)
        aperte = []

        def __init__(self, archivio, discogs, mb, genitore=None, **kw):
            super().__init__()
            Finta.aperte.append(kw)
            self.archivio = archivio

        def setWindowTitle(self, t):
            pass

        def open(self):
            emetti(self)

    return Finta


def test_cambia_edizione(qapp, archivio, tre):
    from aiuti import fixture
    from discoteca.fonti.mappatura import release_da_discogs
    nuova = release_da_discogs(fixture("discogs_release_minima.json"))
    classe = nuovo_disco_finto(lambda d: d.edizione_scelta.emit(nuova))
    fabbrica = Fabbrica()
    f = apri(archivio, fabbrica=fabbrica, classe_nuovo_disco=classe)
    f.scheda.cambia_edizione_richiesta.emit(tre[0])
    assert classe.aperte[-1]["solo_scelta"] is True
    conn = archivio.connessione()
    rid = leggi_copia(conn, tre[0])["release_id"]
    assert conn.execute("select discogs_id from release where id=?", (rid,)).fetchone()[0] == 7654321
    f.close()


def test_nuovo_disco_seleziona_il_salvato(qapp, archivio, tre):
    conn = archivio.connessione()
    nuovo = []

    def salva(d):
        nuovo.append(nuova_copia(d.archivio.connessione(), "Appena Salvato", "Io", "CD"))
        d.disco_salvato.emit(nuovo[0])

    f = apri(archivio, classe_nuovo_disco=nuovo_disco_finto(salva))
    f.azione_nuovo.trigger()
    assert f.tabella.model().rowCount() == 4
    assert f.copia_selezionata() == nuovo[0]
    f.close()


def test_cerca_in_ricordato_alla_riapertura(qapp, archivio, tre):
    f = apri(archivio)
    assert f.pannello.campo.currentData() == "tutto"
    f.pannello.campo.setCurrentIndex(f.pannello.campo.findData("musicista"))
    f.close()
    g = apri(archivio)
    assert g.pannello.campo.currentData() == "musicista"
    assert "musicista" in g.pannello.ricerca.placeholderText().lower()
    g.close()


def test_cerca_in_valore_non_valido_torna_a_tutto(qapp, archivio, tre):
    from PySide6.QtCore import QSettings
    s = QSettings(str(archivio.cartella_dati / "interfaccia.ini"), QSettings.Format.IniFormat)
    s.setValue("ricerca/campo", "boh")
    s.sync()
    f = apri(archivio)
    assert f.pannello.campo.currentData() == "tutto"
    f.close()
