from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton

from aiuti import nuova_copia
from discoteca.db.repository import leggi_copia
from discoteca.ui.dialogo_elimina import chiedi_eliminazione
from discoteca.ui.modulo_copia import DialogoModifica, ModuloCopia


def test_valori_andata_e_ritorno(qapp):
    m = ModuloCopia()
    m.imposta({"stato_supporto": "Very Good Plus (VG+)", "scaffale": "A1", "valutazione": None})
    v = m.valori()
    assert v["stato_supporto"] == "Very Good Plus (VG+)" and v["scaffale"] == "A1"
    assert v["valutazione"] is None and v["note"] is None and v["prezzo_pagato"] is None
    assert v["stato_copertina"] is None and v["valuta"] == "EUR"
    m.imposta({"prezzo_pagato": 9.9, "valutazione": 4, "note": "  ", "data_acquisto": "2025-03-01"})
    v = m.valori()
    assert v["prezzo_pagato"] == 9.9 and v["valutazione"] == 4 and v["note"] is None
    assert v["data_acquisto"] == "2025-03-01"


def test_sessione(qapp):
    m = ModuloCopia()
    m.imposta({"scaffale": "C2", "stato_supporto": "Mint (M)", "note": "x"})
    assert m.mantieni_per_sessione() == {"scaffale": "C2", "stato_supporto": "Mint (M)",
                                         "stato_copertina": None, "valuta": "EUR"}


def test_data_non_valida(qapp):
    m = ModuloCopia()
    m.data.setText("31/12/2026")
    assert not m.valido() and "AAAA-MM-GG" in m.messaggio.text()
    m.data.setText("2026-12-31")
    assert m.valido() and not m.messaggio.text()


def test_dialogo_modifica_salva(qapp, archivio):
    db = archivio.connessione()
    cid = nuova_copia(db, discogs_id=1, discogs_instance_id=9, discogs_folder_id=1)
    d = DialogoModifica(db, cid)
    d.modulo.supporto.setCurrentText("Good (G)")
    d.salva()
    c = leggi_copia(db, cid)
    assert c["stato_supporto"] == "Good (G)" and c["stato_discogs"] == "da_inviare"
    assert db.execute("select tipo from operazione_discogs").fetchone()[0] == "aggiorna_campi"


def test_dialogo_modifica_data_errata_non_salva(qapp, archivio):
    db = archivio.connessione()
    cid = nuova_copia(db)
    d = DialogoModifica(db, cid)
    d.modulo.data.setText("ieri")
    assert not d.pulsante_salva.isEnabled()


def _premi_quando_aperto(testo):
    def premi():
        box = QApplication.activeModalWidget()
        next(b for b in box.findChildren(QPushButton) if b.text() == testo).click()
    QTimer.singleShot(0, premi)


def _pulsanti_azione(qapp, con_istanza):
    visti = []
    def guarda():
        box = QApplication.activeModalWidget()
        visti.extend(b.text() for b in box.findChildren(QPushButton))
        box.reject()
    QTimer.singleShot(0, guarda)
    chiedi_eliminazione(None, con_istanza)
    return visti


def test_chiedi_eliminazione(qapp):
    assert "Elimina anche da Discogs" in _pulsanti_azione(qapp, True)
    assert "Elimina anche da Discogs" not in _pulsanti_azione(qapp, False)
    _premi_quando_aperto("Elimina anche da Discogs")
    assert chiedi_eliminazione(None, True) == "anche_discogs"
    _premi_quando_aperto("Elimina solo in locale")
    assert chiedi_eliminazione(None, True) == "locale"
    _premi_quando_aperto("Annulla")
    assert chiedi_eliminazione(None, True) is None
