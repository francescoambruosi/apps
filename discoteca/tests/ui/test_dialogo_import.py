import time

from aiuti import a_riposo, attendi, fixture, png
from discoteca.db.repository import cerca_copie
from discoteca.ui.dialogo_import import DialogoImport, stima_testo


class ClientFinto:
    def __init__(self, lento=0.0, alla_prima_release=None):
        self.lento = lento
        self.alla_prima_release = alla_prima_release
        self.release_chieste = []

    def campi_collezione(self):
        return fixture("discogs_campi.json")

    def pagina_collezione(self, pagina, per_pagina=100):
        time.sleep(self.lento)
        return fixture(f"discogs_collezione_pagina{pagina}.json")

    def release(self, rid):
        time.sleep(self.lento)
        if not self.release_chieste and self.alla_prima_release:
            self.alla_prima_release()
        self.release_chieste.append(rid)
        return fixture("discogs_release_completa.json" if rid == 1234567 else "discogs_release_minima.json")

    def scarica(self, url):
        return png()


def concludi(d):
    esiti = []
    d.concluso.connect(esiti.append)
    d.avvia()
    assert attendi(lambda: esiti)
    return esiti[0]


def test_import_completo(qapp, archivio):
    d = DialogoImport(archivio, ClientFinto(), "Importa collezione Discogs")
    assert d.windowTitle() == "Importa collezione Discogs"
    esito = concludi(d)
    assert esito.copie_nuove == 3 and not esito.interrotto
    assert d.barra.value() == d.barra.maximum()
    assert "3 dischi nuovi" in d.riepilogo.text()
    assert "2 schede completate" in d.riepilogo.text()
    assert len(cerca_copie(archivio.connessione())) == 3
    assert not d.in_corso()
    assert d.pulsante_pausa.isHidden() or not d.pulsante_pausa.isEnabled()


def test_pausa_e_ripresa(qapp, archivio):
    d = None
    client = ClientFinto(alla_prima_release=lambda: d.ferma())
    d = DialogoImport(archivio, client, "Importa collezione Discogs")
    esito = concludi(d)
    assert esito.interrotto
    assert d.pulsante_pausa.text() == "Riprendi" and d.pulsante_pausa.isEnabled()
    assert len(client.release_chieste) == 1
    esiti = []
    d.concluso.connect(esiti.append)
    d.pulsante_pausa.click()
    assert attendi(lambda: esiti)
    assert not esiti[0].interrotto
    assert len(client.release_chieste) == 2   # riparte dalla release mancante


def test_etichetta_della_fase(qapp, archivio):
    d = DialogoImport(archivio, ClientFinto(), "Importa collezione Discogs")
    fasi = []
    d.fase.setText = lambda t, _orig=d.fase.setText: (fasi.append(t), _orig(t))
    concludi(d)
    assert "Lettura elenco: pagina 1 di 2" in fasi
    assert "Dettagli: 2 di 2" in fasi


def test_chiusura_durante_import(qapp, archivio):
    client = ClientFinto(lento=0.3)
    d = DialogoImport(archivio, client, "Controlla novità su Discogs")
    d.show()
    d.avvia()
    assert attendi(lambda: "pagina 1 di 2" in d.fase.text())   # import davvero a metà
    assert d.in_corso()
    d.close()
    assert not d.in_corso()
    a_riposo()   # il segnale finale arriva dopo la chiusura: nessuna eccezione
    # fermato tra un elemento e l'altro: le schede di dettaglio restano per il prossimo import
    assert client.release_chieste == []


def test_stima_testo():
    assert stima_testo(None) == ""
    assert stima_testo(20) == "meno di un minuto"
    assert stima_testo(5 * 60) == "circa 5 min"
    assert stima_testo(100 * 60) == "circa 1 h 40 min"
    assert stima_testo(2 * 3600) == "circa 2 h"
