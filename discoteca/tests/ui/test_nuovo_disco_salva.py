from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from aiuti import DiscogsFinto, MBFinto, a_riposo, attendi, png, risultato_discogs, senza_rete
from discoteca.db.repository import copie_per_barcode, leggi_copia
from discoteca.ui.nuovo_disco import FinestraNuovoDisco

CODICE = "8012345678906"


def pronta(archivio, discogs=None, scarica=senza_rete):
    discogs = discogs or DiscogsFinto({CODICE: [risultato_discogs()]})
    f = FinestraNuovoDisco(archivio, discogs, MBFinto(), scarica_immagine=scarica)
    f.show()
    return f


def scegli(f, codice=CODICE):
    f.codice.setText(codice)
    QTest.keyClick(f.codice, Qt.Key.Key_Return)
    assert attendi(lambda: f.candidati() and not f.in_ricerca())
    QTest.keyClick(f.codice, Qt.Key.Key_Return)
    assert attendi(lambda: f.pagine.currentIndex() == 1)


def stato(archivio, cid):
    return leggi_copia(archivio.connessione(), cid)


def test_salva_e_invia_a_discogs(qapp, archivio):
    d = DiscogsFinto({CODICE: [risultato_discogs()]})
    f = pronta(archivio, d)
    salvati = []
    f.disco_salvato.connect(salvati.append)
    scegli(f)
    assert "Banana Republic" in f.riassunto.text()
    f.modulo.scaffale.setText("C2")
    f.pulsante_salva.click()
    assert len(salvati) == 1
    cid = salvati[0]
    assert stato(archivio, cid)["scaffale"] == "C2"
    assert attendi(lambda: stato(archivio, cid)["stato_discogs"] == "sincronizzato")
    assert d.aggiunte == [(1234567, 1)]
    assert f.result() == 1  # "Salva" chiude la finestra


def test_salva_e_nuovo_mantiene_la_sessione(qapp, archivio):
    f = pronta(archivio)
    scegli(f)
    f.modulo.scaffale.setText("C2")
    f.modulo.supporto.setCurrentText("Very Good Plus (VG+)")
    f.modulo.data.setText("2026-12-01")
    f.pulsante_salva_nuovo.click()
    a_riposo()
    assert f.pagine.currentIndex() == 0
    assert f.codice.text() == ""
    attendi(lambda: f.codice.hasFocus(), 1000)
    assert f.codice.hasFocus()
    assert f.release_scelta is None and f.candidati() == []
    scegli(f)
    assert f.modulo.scaffale.text() == "C2"
    assert f.modulo.supporto.currentText() == "Very Good Plus (VG+)"
    assert f.modulo.data.text() == ""          # la data non si porta dietro


def test_ctrl_invio_salva_e_nuovo(qapp, archivio):
    f = pronta(archivio)
    salvati = []
    f.disco_salvato.connect(salvati.append)
    scegli(f)
    QTest.keyClick(f.modulo.scaffale, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    a_riposo()
    assert len(salvati) == 1 and f.pagine.currentIndex() == 0


def test_data_non_valida_blocca_il_salvataggio(qapp, archivio):
    f = pronta(archivio)
    scegli(f)
    f.modulo.data.setText("1/12/2026")
    assert not f.pulsante_salva.isEnabled() and not f.pulsante_salva_nuovo.isEnabled()
    assert f.salva() is None


def test_indietro_torna_alla_ricerca(qapp, archivio):
    f = pronta(archivio)
    scegli(f)
    f.pulsante_indietro.click()
    assert f.pagine.currentIndex() == 0
    assert len(f.candidati()) == 1


def test_copertina_salvata(qapp, archivio):
    f = pronta(archivio, scarica=lambda url: png())
    salvati = []
    f.disco_salvato.connect(salvati.append)
    scegli(f)
    f.pulsante_salva.click()
    rid = stato(archivio, salvati[0])["release_id"]
    percorso = archivio.connessione().execute(
        "select percorso_locale from immagine where release_id=? and percorso_locale is not null",
        (rid,)).fetchone()[0]
    assert percorso and (archivio.cartella_dati / percorso).exists()


def test_copertina_che_fallisce_non_blocca(qapp, archivio):
    def rotta(url):
        raise OSError("rete giù")
    f = pronta(archivio, scarica=rotta)
    salvati = []
    f.disco_salvato.connect(salvati.append)
    scegli(f)
    f.pulsante_salva.click()
    assert len(salvati) == 1


def test_manuale_richiede_titolo_e_artista(qapp, archivio):
    f = pronta(archivio, DiscogsFinto())
    f.codice.setText(CODICE)
    QTest.keyClick(f.codice, Qt.Key.Key_Return)
    assert attendi(lambda: f.ultimo_esito is not None)
    f.pulsante_manuale.click()
    m = f.dialogo_manuale
    assert m.codice.text() == CODICE           # precompilato dall'ultima ricerca
    assert not m.pulsante_avanti.isEnabled()
    m.titolo.setText("Nastro")
    assert not m.pulsante_avanti.isEnabled()
    m.artista.setText("Ignoto")
    assert m.pulsante_avanti.isEnabled()


def test_manuale_salvato_non_su_discogs(qapp, archivio):
    d = DiscogsFinto()
    f = pronta(archivio, d)
    salvati = []
    f.disco_salvato.connect(salvati.append)
    f.pulsante_manuale.click()
    m = f.dialogo_manuale
    m.titolo.setText("Nastro")
    m.artista.setText("Ignoto")
    m.codice.setText(CODICE)
    m.formato.setCurrentText("Cassette")
    m.descrizioni.setText("Album, C60")
    m.pulsante_avanti.click()
    assert attendi(lambda: f.pagine.currentIndex() == 1)
    r = f.release_scelta
    assert (r.fonte, r.titolo, r.artisti_testo) == ("manuale", "Nastro", "Ignoto")
    assert r.formati[0].nome == "Cassette" and r.formati[0].descrizioni == ["Album", "C60"]
    f.pulsante_salva.click()
    a_riposo()
    cid = salvati[0]
    assert stato(archivio, cid)["stato_discogs"] == "non_su_discogs"
    assert copie_per_barcode(archivio.connessione(), CODICE) == [cid]
    assert d.aggiunte == []


def test_invio_in_pagina_due_salva(qapp, archivio):
    f = pronta(archivio)
    salvati = []
    f.disco_salvato.connect(salvati.append)
    scegli(f)
    f.modulo.scaffale.setFocus()
    QTest.keyClick(f.modulo.scaffale, Qt.Key.Key_Return)
    a_riposo()
    assert len(salvati) == 1 and f.result() == 1


def test_invio_in_pagina_uno_non_salva(qapp, archivio):
    f = pronta(archivio)
    salvati = []
    f.disco_salvato.connect(salvati.append)
    scegli(f)
    f.pulsante_indietro.click()
    QTest.keyClick(f.codice, Qt.Key.Key_Return)   # stesso codice: riconferma l'edizione
    a_riposo()
    assert salvati == [] and f.pagine.currentIndex() == 1
