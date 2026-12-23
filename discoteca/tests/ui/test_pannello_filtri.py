from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from discoteca.ui.pannello_filtri import PannelloFiltri

INIZIALI = {"testo": "", "campo": "tutto", "formati": None, "stato_discogs": None, "cartella_discogs": None,
            "includi_cestino": False}


def test_stato_iniziale(qapp):
    assert PannelloFiltri().filtri() == INIZIALI


def test_formato_emette_subito(qapp):
    p = PannelloFiltri()
    ricevuti = []
    p.filtri_cambiati.connect(ricevuti.append)
    p.casella_formato["Cassette"].setChecked(True)
    assert ricevuti[-1] == {**INIZIALI, "formati": ["Cassette"]}


def test_testo_con_attesa(qapp):
    p = PannelloFiltri()
    ricevuti = []
    p.filtri_cambiati.connect(ricevuti.append)
    QTest.keyClicks(p.ricerca, "batt")
    assert ricevuti == []
    QTest.qWait(250)
    assert len(ricevuti) == 1 and ricevuti[0]["testo"] == "batt"


def test_stato_cartella_cestino(qapp):
    p = PannelloFiltri()
    p.imposta_cartelle([1, 5])
    p.stato.setCurrentIndex(p.stato.findText("Errore invio"))
    p.cartella.setCurrentIndex(p.cartella.findData(5))
    p.cestino.setChecked(True)
    f = p.filtri()
    assert (f["stato_discogs"], f["cartella_discogs"], f["includi_cestino"]) == ("errore", 5, True)


def test_imposta_cartelle_conserva_scelta(qapp):
    p = PannelloFiltri()
    p.imposta_cartelle([1, 5])
    p.cartella.setCurrentIndex(p.cartella.findData(5))
    p.imposta_cartelle([1, 5, 7])
    assert p.filtri()["cartella_discogs"] == 5


def test_cerca_in_artista_o_musicista(qapp):
    p = PannelloFiltri()
    assert [p.campo.itemText(i) for i in range(p.campo.count())] == ["Tutto", "Artista", "Musicista"]
    ricevuti = []
    p.filtri_cambiati.connect(ricevuti.append)
    p.campo.setCurrentIndex(p.campo.findData("musicista"))
    assert ricevuti[-1]["campo"] == "musicista"
    assert "musicista" in p.ricerca.placeholderText().lower()


def test_imposta_campo(qapp):
    p = PannelloFiltri()
    p.imposta_campo("artista")
    assert p.filtri()["campo"] == "artista"
    p.imposta_campo("inesistente")
    assert p.filtri()["campo"] == "tutto"
