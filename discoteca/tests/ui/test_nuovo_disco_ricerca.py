import threading

from PySide6.QtCore import QThreadPool, Qt
from PySide6.QtTest import QTest

from aiuti import (
    DiscogsFinto, MBFinto, a_riposo, attendi, fixture, nuova_copia, risultato_discogs, senza_rete,
)
from discoteca.ui.nuovo_disco import FinestraNuovoDisco

CODICE = "8012345678906"


def finestra(archivio, discogs, mb=None, **kw):
    f = FinestraNuovoDisco(archivio, discogs, mb or MBFinto(), scarica_immagine=senza_rete, **kw)
    f.show()
    return f


def cerca(f, codice=CODICE):
    f.codice.setText(codice)
    QTest.keyClick(f.codice, Qt.Key.Key_Return)
    assert attendi(lambda: f.ultimo_esito is not None and not f.in_ricerca())


def test_focus_iniziale_sul_codice(qapp, archivio):
    f = finestra(archivio, DiscogsFinto())
    attendi(lambda: f.codice.hasFocus(), 1000)
    assert f.codice.hasFocus()


def test_un_risultato_selezionato_ma_non_scelto(qapp, archivio):
    f = finestra(archivio, DiscogsFinto({CODICE: [risultato_discogs()]}))
    cerca(f)
    assert len(f.candidati()) == 1
    assert f.lista.currentRow() == 0
    assert f.release_scelta is None


def test_invio_conferma_e_emette_una_volta(qapp, archivio):
    f = finestra(archivio, DiscogsFinto({CODICE: [risultato_discogs()]}))
    emesse = []
    f.edizione_scelta.connect(emesse.append)
    cerca(f)
    QTest.keyClick(f.codice, Qt.Key.Key_Return)   # stesso codice: conferma
    assert attendi(lambda: f.release_scelta is not None)
    a_riposo()
    assert f.release_scelta.discogs_id == 1234567
    assert len(emesse) == 1 and emesse[0] is f.release_scelta


def test_ricerca_superata_ignorata(qapp, archivio):
    QThreadPool.globalInstance().setMaxThreadCount(max(4, QThreadPool.globalInstance().maxThreadCount()))
    primo, secondo = "4006381333931", "5012345678900"
    sblocca = threading.Event()
    d = DiscogsFinto({primo: [risultato_discogs(7654321, "Vecchio - Superato")],
                      secondo: [risultato_discogs(1234567, "Nuovo - Giusto")]},
                     attese={primo: sblocca})
    f = finestra(archivio, d)
    f.avvia_ricerca(codice=primo)
    f.avvia_ricerca(codice=secondo)
    assert attendi(lambda: [c.titolo for c in f.candidati()] == ["Giusto"])
    sblocca.set()
    a_riposo()
    assert [c.titolo for c in f.candidati()] == ["Giusto"]
    assert not f.in_ricerca()


def test_codice_gia_posseduto(qapp, archivio):
    nuova_copia(archivio.connessione(), barcode=CODICE)
    f = finestra(archivio, DiscogsFinto({CODICE: [risultato_discogs()]}))
    cerca(f)
    assert "Hai già questo disco" in f.avviso.text()
    assert not f.avviso.isHidden()
    assert f.pulsante_usa.isEnabled()


def test_senza_discogs_usa_musicbrainz(qapp, archivio):
    mb = MBFinto(fixture("mb_ricerca_barcode.json")["releases"])
    f = finestra(archivio, None, mb)
    cerca(f, "730003711527")
    assert f.candidati() and all(c.fonte == "musicbrainz" for c in f.candidati())
    assert "MusicBrainz" in f.lista.item(0).text()


def test_ricerca_per_testo(qapp, archivio):
    d = DiscogsFinto(per_testo=[risultato_discogs()])
    f = finestra(archivio, d)
    f.testo.setText("dmm 1")
    f.pulsante_cerca.click()
    assert attendi(lambda: len(f.candidati()) == 1)
    assert d.ricerche[-1]["testo"] == "dmm 1"


def test_confronta_matrice(qapp, archivio):
    d = DiscogsFinto({CODICE: [risultato_discogs(1234567), risultato_discogs(7654321, "B - Senza")]})
    f = finestra(archivio, d)
    cerca(f)
    assert f.confronta("dmm 1a", "") == [True, False]
    assert sorted(d.dettagli) == [1234567, 7654321]
    # dettagli in cache: la scelta non li riscarica
    f.usa_selezionata()
    assert attendi(lambda: f.release_scelta is not None)
    assert sorted(d.dettagli) == [1234567, 7654321]


def test_solo_scelta_chiude_la_finestra(qapp, archivio):
    f = finestra(archivio, DiscogsFinto({CODICE: [risultato_discogs()]}), solo_scelta=True)
    cerca(f)
    f.usa_selezionata()
    assert attendi(lambda: f.result() == 1)
