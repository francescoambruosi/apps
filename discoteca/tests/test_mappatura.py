import json

from conftest import carica_fixture
from discoteca.fonti.mappatura import (
    campi_da_json, copia_da_voce_collezione, pulisci_nome_artista, release_da_discogs,
)


def test_pulisci_nome_artista():
    assert pulisci_nome_artista("Mina (3)") == "Mina"
    assert pulisci_nome_artista("Area (2) (Band)") == "Area (2) (Band)"
    assert pulisci_nome_artista("Prince") == "Prince"


def test_release_completa():
    j = carica_fixture("discogs_release_completa.json")
    r = release_da_discogs(j)
    assert r.discogs_id == 1234567
    assert r.discogs_master_id == 77777
    assert r.fonte == "discogs"
    assert r.artisti_testo == "Lucio Dalla & Francesco De Gregori"
    assert [(e.nome, e.catno) for e in r.etichette] == [("RCA", "PL 31466"), ("RCA Italiana", "PL 31466")]
    assert r.formati[0].nome == "CD"
    assert r.formati[0].quantita == 1
    assert r.formati[0].descrizioni == ["Album", "Reissue"]
    assert ("Barcode", "0 35627 44012 4") in [(i.tipo, i.valore) for i in r.identificativi]
    assert r.tracce[0].tipo == "heading" and r.tracce[1].titolo == "Banana Republic"
    assert r.immagini[0].tipo == "primary"
    assert r.anno == 1979 and r.paese == "Italy"
    assert json.loads(r.json_fonte)["id"] == r.discogs_id


def test_release_minima():
    r = release_da_discogs(carica_fixture("discogs_release_minima.json"))
    assert r.anno is None
    assert r.artisti_testo == "Mina"
    assert r.identificativi == [] and r.immagini == [] and r.stili == [] and r.generi == []
    assert r.formati[0].descrizioni == []


def test_nome_alternativo_anv():
    j = carica_fixture("discogs_release_minima.json")
    j["artists"][0]["anv"] = "La Tigre di Cremona"
    assert release_da_discogs(j).artisti_testo == "La Tigre di Cremona"


def test_voce_collezione():
    campi = campi_da_json(carica_fixture("discogs_campi.json"))
    assert (campi.supporto, campi.copertina, campi.note) == (1, 2, 3)
    pag = carica_fixture("discogs_collezione_pagina1.json")
    c = copia_da_voce_collezione(pag["releases"][0], campi)
    assert c.release_discogs_id == 1234567
    assert c.discogs_instance_id == 900001
    assert c.discogs_folder_id == 1
    assert c.stato_supporto == "Near Mint (NM or M-)"
    assert c.stato_copertina == "Very Good Plus (VG+)"
    assert c.note == "Prima copia"
    assert c.valutazione == 4
    assert c.aggiunto_il == "2019-05-01T10:00:00-07:00"
    c2 = copia_da_voce_collezione(pag["releases"][1], campi)
    assert c2.valutazione is None and c2.note is None and c2.stato_supporto is None
