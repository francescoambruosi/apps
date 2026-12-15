"""Campi della copia posseduta: usato in "Nuovo disco" e in "Modifica"."""
from __future__ import annotations

import re
from datetime import date

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLabel, QLineEdit,
    QPlainTextEdit, QSpinBox, QVBoxLayout, QWidget,
)

from discoteca.db.repository import leggi_copia
from discoteca.servizi.copie import modifica_copia
from discoteca.ui.testi import SCALA_COPERTINA, SCALA_SUPPORTO

CAMPI_SESSIONE = ("scaffale", "stato_supporto", "stato_copertina", "valuta")
_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _data_valida(testo: str) -> bool:
    if not testo:
        return True
    if not _DATA.match(testo):
        return False
    try:
        date.fromisoformat(testo)
    except ValueError:
        return False
    return True


class ModuloCopia(QWidget):
    validita_cambiata = Signal(bool)

    def __init__(self, genitore=None):
        super().__init__(genitore)
        f = QFormLayout(self)
        self.supporto = QComboBox(); self.supporto.addItems([""] + SCALA_SUPPORTO)
        self.copertina = QComboBox(); self.copertina.addItems([""] + SCALA_COPERTINA)
        self.valutazione = QSpinBox(); self.valutazione.setRange(0, 5)
        self.valutazione.setSpecialValueText("nessuna")
        self.scaffale = QLineEdit()
        self.prezzo = QDoubleSpinBox(); self.prezzo.setRange(0, 100000); self.prezzo.setDecimals(2)
        self.prezzo.setSpecialValueText(" ")
        self.valuta = QLineEdit("EUR"); self.valuta.setMaxLength(3)
        self.data = QLineEdit(); self.data.setPlaceholderText("AAAA-MM-GG")
        self.luogo = QLineEdit()
        self.note = QPlainTextEdit(); self.note.setFixedHeight(70)
        self.messaggio = QLabel(); self.messaggio.setStyleSheet("color: #b00020;")
        for etichetta, w in (("Stato disco", self.supporto), ("Stato copertina", self.copertina),
                             ("Valutazione", self.valutazione), ("Scaffale", self.scaffale),
                             ("Prezzo pagato", self.prezzo), ("Valuta", self.valuta),
                             ("Data d'acquisto", self.data), ("Luogo d'acquisto", self.luogo),
                             ("Note", self.note)):
            f.addRow(etichetta, w)
        f.addRow("", self.messaggio)
        self.data.textChanged.connect(self._controlla)

    def _controlla(self, *_):
        ok = self.valido()
        self.messaggio.setText("" if ok else "Data nel formato AAAA-MM-GG")
        self.validita_cambiata.emit(ok)

    def valido(self) -> bool:
        return _data_valida(self.data.text().strip())

    def valori(self) -> dict:
        def testo(s: str):
            s = s.strip()
            return s or None
        return {
            "stato_supporto": testo(self.supporto.currentText()),
            "stato_copertina": testo(self.copertina.currentText()),
            "valutazione": self.valutazione.value() or None,
            "scaffale": testo(self.scaffale.text()),
            "prezzo_pagato": self.prezzo.value() or None,
            "valuta": testo(self.valuta.text().upper()),
            "data_acquisto": testo(self.data.text()),
            "luogo_acquisto": testo(self.luogo.text()),
            "note": testo(self.note.toPlainText()),
        }

    def imposta(self, valori: dict) -> None:
        if "stato_supporto" in valori:
            self.supporto.setCurrentText(valori["stato_supporto"] or "")
        if "stato_copertina" in valori:
            self.copertina.setCurrentText(valori["stato_copertina"] or "")
        if "valutazione" in valori:
            self.valutazione.setValue(valori["valutazione"] or 0)
        if "scaffale" in valori:
            self.scaffale.setText(valori["scaffale"] or "")
        if "prezzo_pagato" in valori:
            self.prezzo.setValue(valori["prezzo_pagato"] or 0)
        if "valuta" in valori:
            self.valuta.setText(valori["valuta"] or "EUR")
        if "data_acquisto" in valori:
            self.data.setText(valori["data_acquisto"] or "")
        if "luogo_acquisto" in valori:
            self.luogo.setText(valori["luogo_acquisto"] or "")
        if "note" in valori:
            self.note.setPlainText(valori["note"] or "")

    def mantieni_per_sessione(self) -> dict:
        v = self.valori()
        return {k: v[k] for k in CAMPI_SESSIONE}


class DialogoModifica(QDialog):
    def __init__(self, conn, copia_id: int, genitore=None):
        super().__init__(genitore)
        self.setWindowTitle("Modifica copia")
        self.conn, self.copia_id = conn, copia_id
        lay = QVBoxLayout(self)
        self.modulo = ModuloCopia()
        copia = leggi_copia(conn, copia_id)
        self.modulo.imposta({k: copia[k] for k in copia.keys()})
        lay.addWidget(self.modulo)
        pulsanti = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.pulsante_salva = pulsanti.button(QDialogButtonBox.StandardButton.Save)
        self.pulsante_salva.setText("Salva")
        pulsanti.button(QDialogButtonBox.StandardButton.Cancel).setText("Annulla")
        pulsanti.accepted.connect(self.salva)
        pulsanti.rejected.connect(self.reject)
        self.modulo.validita_cambiata.connect(self.pulsante_salva.setEnabled)
        lay.addWidget(pulsanti)

    def salva(self) -> None:
        if not self.modulo.valido():
            return
        modifica_copia(self.conn, self.copia_id, self.modulo.valori())
        self.accept()
