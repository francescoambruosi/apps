"""Pannello di ricerca e filtri dell'elenco."""
from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QGroupBox, QLabel, QLineEdit, QVBoxLayout, QWidget,
)

from discoteca.ui.testi import FORMATI_FILTRO, STATI_DISCOGS, etichetta_formato, etichetta_stato

ATTESA_RICERCA_MS = 150

# Dove cercare il testo: valore per cerca_copie → (voce del menu, suggerimento nella casella).
CAMPI = {
    "tutto": ("Tutto", "Cerca artista, titolo, brano, etichetta…"),
    "artista": ("Artista", "Cerca per artista del disco…"),
    "musicista": ("Musicista", "Cerca un musicista: tutti i dischi in cui suona…"),
}


class PannelloFiltri(QWidget):
    filtri_cambiati = Signal(dict)

    def __init__(self, genitore=None):
        super().__init__(genitore)
        lay = QVBoxLayout(self)

        self.ricerca = QLineEdit()
        self.ricerca.setPlaceholderText("Cerca artista, titolo, brano, etichetta…")
        self.ricerca.setClearButtonEnabled(True)
        lay.addWidget(self.ricerca)
        self._timer = QTimer(self, singleShot=True, interval=ATTESA_RICERCA_MS)
        self._timer.timeout.connect(self._emetti)
        self.ricerca.textChanged.connect(lambda _: self._timer.start())

        lay.addWidget(QLabel("Cerca in"))
        self.campo = QComboBox()
        for valore, (voce, _) in CAMPI.items():
            self.campo.addItem(voce, valore)
        self.campo.currentIndexChanged.connect(self._campo_cambiato)
        lay.addWidget(self.campo)

        gruppo = QGroupBox("Formato")
        lg = QVBoxLayout(gruppo)
        self.casella_formato: dict[str, QCheckBox] = {}
        for nome in FORMATI_FILTRO:
            c = QCheckBox(etichetta_formato(nome))
            c.toggled.connect(self._emetti)
            lg.addWidget(c)
            self.casella_formato[nome] = c
        lay.addWidget(gruppo)

        lay.addWidget(QLabel("Stato Discogs"))
        self.stato = QComboBox()
        self.stato.addItem("Tutti", None)
        for s in STATI_DISCOGS:
            self.stato.addItem(etichetta_stato(s), s)
        self.stato.currentIndexChanged.connect(self._emetti)
        lay.addWidget(self.stato)

        lay.addWidget(QLabel("Cartella Discogs"))
        self.cartella = QComboBox()
        self.cartella.addItem("Tutte", None)
        self.cartella.currentIndexChanged.connect(self._emetti)
        lay.addWidget(self.cartella)

        self.cestino = QCheckBox("Mostra cestino")
        self.cestino.toggled.connect(self._emetti)
        lay.addWidget(self.cestino)
        lay.addStretch(1)

    def imposta_cartelle(self, cartelle: list[int]) -> None:
        scelta = self.cartella.currentData()
        self.cartella.blockSignals(True)
        self.cartella.clear()
        self.cartella.addItem("Tutte", None)
        for c in cartelle:
            self.cartella.addItem(f"Cartella {c}", c)
        indice = self.cartella.findData(scelta) if scelta is not None else 0
        self.cartella.setCurrentIndex(max(indice, 0))
        self.cartella.blockSignals(False)

    def filtri(self) -> dict:
        formati = [n for n, c in self.casella_formato.items() if c.isChecked()]
        return {
            "testo": self.ricerca.text().strip(),
            "campo": self.campo.currentData(),
            "formati": formati or None,
            "stato_discogs": self.stato.currentData(),
            "cartella_discogs": self.cartella.currentData(),
            "includi_cestino": self.cestino.isChecked(),
        }

    def imposta_campo(self, valore) -> None:
        """Sceglie dove cercare; un valore sconosciuto (per esempio da un file rovinato) vale "tutto"."""
        indice = self.campo.findData(valore if valore in CAMPI else "tutto")
        self.campo.setCurrentIndex(indice)
        self.ricerca.setPlaceholderText(CAMPI[self.campo.currentData()][1])

    def _campo_cambiato(self, *_):
        self.ricerca.setPlaceholderText(CAMPI[self.campo.currentData()][1])
        self._emetti()

    def _emetti(self, *_):
        self._timer.stop()
        self.filtri_cambiati.emit(self.filtri())
