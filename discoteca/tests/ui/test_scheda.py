from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGroupBox, QLabel, QPushButton

from aiuti import fixture, nuova_copia
from discoteca.db.repository import aggiorna_copia, inserisci_copia, salva_release
from discoteca.fonti.mappatura import release_da_discogs
from discoteca.modelli import CopiaDati
from discoteca.ui.scheda import Scheda


def contenuto_di(w):
    return "\n".join(l.text() for l in w.findChildren(QLabel))


def pulsanti_visibili(w):
    return sorted(b.text() for b in w.findChildren(QPushButton) if not b.isHidden())


def copia_completa(db):
    with db:
        rid = salva_release(db, release_da_discogs(fixture("discogs_release_completa.json")))
        return inserisci_copia(db, rid, CopiaDati(aggiunto_il="x", stato_supporto="Mint (M)", note="Firmato"),
                               "sincronizzato", {"scaffale": "B3", "prezzo_pagato": 12.5, "valuta": "EUR"})


def test_contenuto(qapp, archivio):
    db = archivio.connessione()
    cid = copia_completa(db)
    s = Scheda()
    s.mostra(db, cid, archivio.cartella_dati)
    t = contenuto_di(s)
    for atteso in ["Lucio Dalla & Francesco De Gregori", "Banana Republic", "PL 31466", "Italy · 1979",
                   "Un gelato al limon", "Lato A", "B3", "Su Discogs", "Mint (M)", "Firmato",
                   "DMM-1A", "CD — Album, Reissue", "12,50 EUR", "Nessuna copertina"]:
        assert atteso in t, atteso
    assert "https://www.discogs.com/release/1234567" in t
    assert pulsanti_visibili(s) == ["Cambia edizione", "Elimina", "Modifica"]


def test_senza_discogs_e_segnali(qapp, archivio):
    db = archivio.connessione()
    cid = nuova_copia(db, "Nastro", "Ignoto", "Cassette", "non_su_discogs")
    s = Scheda()
    s.mostra(db, cid, archivio.cartella_dati)
    assert "discogs.com/release" not in contenuto_di(s)
    ricevuti = []
    s.elimina_richiesta.connect(ricevuti.append)
    next(b for b in s.findChildren(QPushButton) if b.text() == "Elimina").click()
    assert ricevuti == [cid]


def test_cestino_mostra_solo_ripristina(qapp, archivio):
    db = archivio.connessione()
    cid = nuova_copia(db)
    with db:
        aggiorna_copia(db, cid, {"eliminato_il": "2026-12-15"})
    s = Scheda()
    s.mostra(db, cid, archivio.cartella_dati)
    assert pulsanti_visibili(s) == ["Ripristina"]


def test_svuota(qapp, archivio):
    db = archivio.connessione()
    s = Scheda()
    s.mostra(db, nuova_copia(db, "X"), archivio.cartella_dati)
    s.svuota()
    assert "X" not in contenuto_di(s) and pulsanti_visibili(s) == []


def test_musicisti_dal_json_discogs(qapp, archivio):
    db = archivio.connessione()
    with db:
        rid = salva_release(db, release_da_discogs(fixture("discogs_crediti.json")))
        cid = inserisci_copia(db, rid, CopiaDati(aggiunto_il="x"), "sincronizzato", {})
    s = Scheda()
    s.mostra(db, cid, archivio.cartella_dati)
    t = contenuto_di(s)
    assert "Musicisti" in [g.title() for g in s.findChildren(QGroupBox)]
    assert "Mario Rossi" in t and "Basso, Contrabbasso" in t
    assert "Giulia Verdi" in t and "Voce, Cori" in t
    assert "Nino Fotografo" not in t   # credito non musicale


def test_senza_crediti_niente_riquadro_musicisti(qapp, archivio):
    db = archivio.connessione()
    s = Scheda()
    s.mostra(db, nuova_copia(db, "Nastro", "Ignoto", "Cassette", "non_su_discogs"), archivio.cartella_dati)
    assert "Musicisti" not in [g.title() for g in s.findChildren(QGroupBox)]
