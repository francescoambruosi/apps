"""Scheda di un disco in sola lettura."""
from __future__ import annotations

import html
import json
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from discoteca.db.repository import carica_release, leggi_copia
from discoteca.fonti.crediti import musicisti_da_discogs
from discoteca.ui.testi import etichetta_formato, etichetta_stato

COPERTINA_L, COPERTINA_A = 500, 550


def _prezzo(valore, valuta) -> str:
    if valore is None:
        return ""
    testo = f"{valore:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{testo} {valuta or ''}".strip()


def _musicisti(r) -> list:
    """Musicisti ricavati dal JSON Discogs salvato col disco; vuoto per le altre fonti."""
    if r.fonte != "discogs" or not r.json_fonte:
        return []
    try:
        return musicisti_da_discogs(json.loads(r.json_fonte))
    except (ValueError, TypeError, AttributeError):
        return []


def _etichetta(testo: str, stile: str = "", ricco: bool = False) -> QLabel:
    l = QLabel(testo)
    l.setWordWrap(True)
    l.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if ricco:
        l.setTextFormat(Qt.TextFormat.RichText)
    if stile:
        l.setStyleSheet(stile)
    return l


class Scheda(QWidget):
    modifica_richiesta = Signal(int)
    elimina_richiesta = Signal(int)
    cambia_edizione_richiesta = Signal(int)
    ripristina_richiesta = Signal(int)

    def __init__(self, genitore=None):
        super().__init__(genitore)
        self._copia_id: int | None = None
        esterno = QVBoxLayout(self)
        scorri = QScrollArea()
        scorri.setWidgetResizable(True)
        self._interno = QWidget()
        self._corpo = QVBoxLayout(self._interno)
        scorri.setWidget(self._interno)
        esterno.addWidget(scorri, 1)

        barra = QHBoxLayout()
        self.p_modifica = QPushButton("Modifica")
        self.p_cambia = QPushButton("Cambia edizione")
        self.p_elimina = QPushButton("Elimina")
        self.p_ripristina = QPushButton("Ripristina")
        for p, segnale in ((self.p_modifica, self.modifica_richiesta),
                           (self.p_cambia, self.cambia_edizione_richiesta),
                           (self.p_elimina, self.elimina_richiesta),
                           (self.p_ripristina, self.ripristina_richiesta)):
            p.clicked.connect(lambda _=False, s=segnale: self._copia_id is not None and s.emit(self._copia_id))
            barra.addWidget(p)
        esterno.addLayout(barra)
        self.svuota()

    # ------------------------------------------------------------------
    def _pulisci(self) -> None:
        while self._corpo.count():
            elemento = self._corpo.takeAt(0)
            if elemento.widget():
                elemento.widget().deleteLater()
                elemento.widget().setParent(None)

    def svuota(self) -> None:
        self._copia_id = None
        self._pulisci()
        self._corpo.addWidget(_etichetta("Seleziona un disco dall'elenco.", "color: gray;"))
        self._corpo.addStretch(1)
        for p in (self.p_modifica, self.p_cambia, self.p_elimina, self.p_ripristina):
            p.hide()

    def mostra(self, conn, copia_id: int, cartella_dati: Path) -> None:
        copia = leggi_copia(conn, copia_id)
        r = carica_release(conn, copia["release_id"])
        self._copia_id = copia_id
        self._pulisci()
        c = self._corpo

        copertina = QLabel()
        copertina.setAlignment(Qt.AlignmentFlag.AlignCenter)
        percorso = conn.execute(
            "select percorso_locale from immagine where release_id=? and percorso_locale is not null "
            "order by posizione limit 1", (copia["release_id"],)).fetchone()
        pm = QPixmap(str(Path(cartella_dati) / percorso[0])) if percorso else QPixmap()
        if pm.isNull():
            copertina.setText("Nessuna copertina")
            copertina.setMinimumHeight(200)
            copertina.setStyleSheet("background: #e8e8e8; color: gray;")
        else:
            copertina.setPixmap(pm.scaled(COPERTINA_L, COPERTINA_A, Qt.AspectRatioMode.KeepAspectRatio,
                                          Qt.TransformationMode.SmoothTransformation))
        c.addWidget(copertina)

        c.addWidget(_etichetta(f"{r.artisti_testo} — {r.titolo}" if r.artisti_testo else r.titolo,
                               "font-size: 18pt; font-weight: bold;"))
        if r.etichette:
            c.addWidget(_etichetta(" / ".join(f"{e.nome} · {e.catno}" if e.catno else e.nome
                                              for e in r.etichette)))
        luogo_anno = " · ".join(x for x in (r.paese or "", str(r.anno) if r.anno else "") if x)
        if luogo_anno:
            c.addWidget(_etichetta(luogo_anno))
        for f in r.formati:
            dettagli = ", ".join(f.descrizioni + ([f.testo] if f.testo else []))
            quantita = f"{f.quantita} × " if f.quantita > 1 else ""
            c.addWidget(_etichetta(f"{quantita}{etichetta_formato(f.nome)}" + (f" — {dettagli}" if dettagli else "")))
        if r.generi or r.stili:
            c.addWidget(_etichetta(", ".join(r.generi + r.stili), "color: gray;"))
        if r.discogs_id:
            url = f"https://www.discogs.com/release/{r.discogs_id}"
            link = _etichetta(f'<a href="{url}">Apri su Discogs</a> <span style="color:gray">{url}</span>', ricco=True)
            link.setOpenExternalLinks(True)
            c.addWidget(link)

        if r.tracce:
            g = QGroupBox("Tracce")
            lt = QVBoxLayout(g)
            righe = []
            for t in r.tracce:
                if t.tipo == "heading":
                    righe.append(f"<b>{html.escape(t.titolo)}</b>")
                else:
                    durata = f" <span style='color:gray'>{html.escape(t.durata)}</span>" if t.durata else ""
                    righe.append(f"{html.escape(t.posizione)}&nbsp;&nbsp;{html.escape(t.titolo)}{durata}")
            lt.addWidget(_etichetta("<br>".join(righe), ricco=True))
            c.addWidget(g)

        musicisti = _musicisti(r)
        if musicisti:
            g = QGroupBox("Musicisti")
            lm = QVBoxLayout(g)
            lm.addWidget(_etichetta("<br>".join(
                f"{html.escape(m.nome)} <span style='color:gray'>— {html.escape(', '.join(m.strumenti))}</span>"
                for m in musicisti), ricco=True))
            c.addWidget(g)

        codici = [i for i in r.identificativi if i.tipo in ("Barcode", "Matrix / Runout")]
        if codici:
            g = QGroupBox("Codici")
            lc = QVBoxLayout(g)
            for i in codici:
                desc = f" ({i.descrizione})" if i.descrizione else ""
                lc.addWidget(_etichetta(f"{i.tipo}{desc}: {i.valore}"))
            c.addWidget(g)

        g = QGroupBox("La mia copia")
        form = QFormLayout(g)
        for nome, valore in (
            ("Stato disco", copia["stato_supporto"]), ("Stato copertina", copia["stato_copertina"]),
            ("Valutazione", "★" * copia["valutazione"] if copia["valutazione"] else None),
            ("Scaffale", copia["scaffale"]), ("Prezzo", _prezzo(copia["prezzo_pagato"], copia["valuta"])),
            ("Acquistato il", copia["data_acquisto"]), ("Acquistato a", copia["luogo_acquisto"]),
            ("Note", copia["note"]),
        ):
            if valore:
                form.addRow(nome, _etichetta(str(valore)))
        stato = etichetta_stato(copia["stato_discogs"])
        if copia["stato_discogs"] == "errore" and copia["errore_discogs"]:
            stato += f" — {copia['errore_discogs']}"
        form.addRow("Discogs", _etichetta(stato))
        if r.note:
            form.addRow("Note di stampa", _etichetta(r.note, "color: gray;"))
        c.addWidget(g)
        c.addStretch(1)

        nel_cestino = copia["eliminato_il"] is not None
        for p in (self.p_modifica, self.p_cambia, self.p_elimina):
            p.setVisible(not nel_cestino)
        self.p_ripristina.setVisible(nel_cestino)
