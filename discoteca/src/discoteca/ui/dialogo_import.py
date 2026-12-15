"""Import della collezione Discogs (o controllo delle novità) con avanzamento e pausa.

L'import è riprendibile: "Pausa" lo ferma tra un elemento e l'altro, "Riprendi" lo fa
ripartire da dove era arrivato. Chiudere la finestra equivale a una pausa ordinata.
"""
from __future__ import annotations

import threading
import time
from collections import deque

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout,
)

from discoteca.servizi.import_discogs import Avanzamento, EsitoImport, importa_collezione
from discoteca.ui.lavoratore import attendi_tutti, esegui

FINESTRA_STIMA = 20


def stima_testo(secondi: float | None) -> str:
    if secondi is None:
        return ""
    minuti = round(secondi / 60)
    if minuti < 1:
        return "meno di un minuto"
    ore, minuti = divmod(minuti, 60)
    if not ore:
        return f"circa {minuti} min"
    return f"circa {ore} h {minuti} min" if minuti else f"circa {ore} h"


class DialogoImport(QDialog):
    concluso = Signal(object)

    def __init__(self, archivio, client, titolo: str, genitore=None):
        super().__init__(genitore)
        self.setWindowTitle(titolo)
        self.setMinimumWidth(480)
        self.archivio = archivio
        self.client = client
        self._ferma = threading.Event()
        self._in_corso = False
        self._giro = 0
        self._tempi: deque[tuple[float, int]] = deque(maxlen=FINESTRA_STIMA)

        lay = QVBoxLayout(self)
        self.fase = QLabel("Pronto")
        self.barra = QProgressBar()
        self.barra.setRange(0, 1)
        self.barra.setValue(0)
        self.stima = QLabel()
        self.riepilogo = QLabel()
        self.riepilogo.setWordWrap(True)
        self.errori = QPlainTextEdit()
        self.errori.setReadOnly(True)
        self.errori.hide()
        for w in (self.fase, self.barra, self.stima, self.riepilogo, self.errori):
            lay.addWidget(w)
        basso = QHBoxLayout()
        basso.addStretch(1)
        self.pulsante_pausa = QPushButton("Pausa")
        self.pulsante_pausa.clicked.connect(self._pausa_o_riprendi)
        self.pulsante_pausa.setEnabled(False)
        self.pulsante_chiudi = QPushButton("Chiudi")
        self.pulsante_chiudi.clicked.connect(self.close)
        basso.addWidget(self.pulsante_pausa)
        basso.addWidget(self.pulsante_chiudi)
        lay.addLayout(basso)

    # --- controllo -----------------------------------------------------------
    def in_corso(self) -> bool:
        return self._in_corso

    def avvia(self) -> None:
        if self._in_corso:
            return
        self._ferma.clear()
        self._in_corso = True
        self._giro += 1
        giro = self._giro
        self._tempi.clear()
        self.riepilogo.setText("")
        self.errori.hide()
        self.stima.setText("")
        self.fase.setText("Avvio…")
        self.pulsante_pausa.setText("Pausa")
        self.pulsante_pausa.setEnabled(True)
        archivio, client, ferma = self.archivio, self.client, self._ferma

        def lavoro(avanzamento):
            return importa_collezione(archivio.connessione(), client, archivio.cartella_dati,
                                      avanzamento=avanzamento, fermati=ferma.is_set)

        j = esegui(lavoro)
        j.avanzamento.connect(lambda a: self._avanza(giro, a))
        j.finito.connect(lambda e: self._finito(giro, e))
        j.fallito.connect(lambda m: self._finito(giro, EsitoImport(errori=[m], interrotto=True)))

    def ferma(self) -> None:
        self._ferma.set()

    def _pausa_o_riprendi(self) -> None:
        if self._in_corso:
            self.ferma()
            self.pulsante_pausa.setText("Mi fermo…")
            self.pulsante_pausa.setEnabled(False)
        else:
            self.avvia()

    # --- avanzamento ---------------------------------------------------------
    def _avanza(self, giro: int, a: Avanzamento) -> None:
        if giro != self._giro:
            return
        if a.fase == "elenco":
            self.fase.setText(f"Lettura elenco: pagina {a.fatti} di {a.totale}")
        else:
            self.fase.setText(f"Dettagli: {a.fatti} di {a.totale}")
        self.barra.setRange(0, max(a.totale, 1))
        self.barra.setValue(a.fatti)
        if a.fase == "dettagli":
            self._tempi.append((time.monotonic(), a.fatti))
            self.stima.setText(stima_testo(self._secondi_mancanti(a)))

    def _secondi_mancanti(self, a: Avanzamento) -> float | None:
        if len(self._tempi) < 2:
            return None
        (t0, n0), (t1, n1) = self._tempi[0], self._tempi[-1]
        if n1 <= n0:
            return None
        return (t1 - t0) / (n1 - n0) * (a.totale - a.fatti)

    def _finito(self, giro: int, esito: EsitoImport) -> None:
        if giro != self._giro:
            return
        self._in_corso = False
        self.stima.setText("")
        k = len(esito.errori)
        testo = (f"{esito.copie_nuove} dischi nuovi, {esito.dettagli_scaricati} schede completate, "
                 f"{k} {'errore' if k == 1 else 'errori'}")
        if esito.interrotto:
            self.fase.setText("In pausa: puoi riprendere ora o la prossima volta")
            self.pulsante_pausa.setText("Riprendi")
            self.pulsante_pausa.setEnabled(True)
        else:
            self.fase.setText("Completato")
            self.barra.setRange(0, 1)
            self.barra.setValue(1)
            self.pulsante_pausa.setEnabled(False)
            self.pulsante_pausa.hide()
        self.riepilogo.setText(testo)
        if esito.errori:
            self.errori.setPlainText("\n".join(esito.errori))
            self.errori.show()
        self.concluso.emit(esito)

    # --- chiusura ------------------------------------------------------------
    def closeEvent(self, evento) -> None:
        if self._in_corso:
            # Pausa ordinata: si ferma tra un elemento e l'altro; riprende al prossimo import.
            self.ferma()
            self.fase.setText("Mi fermo…")
            attendi_tutti(30000)
            self._in_corso = False
            self._giro += 1  # il segnale finale, in arrivo, non riguarda più questa finestra
        super().closeEvent(evento)
