"""Modello a tabella delle copie (righe di cerca_copie)."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QColor, QPixmap, QPixmapCache

from discoteca.ui.testi import etichetta_formato, etichetta_stato

LATO_MINIATURA = 48


def segnaposto(lato: int = LATO_MINIATURA) -> QPixmap:
    chiave = f"segnaposto-{lato}"
    pm = QPixmapCache.find(chiave)
    if pm is None or pm.isNull():
        pm = QPixmap(lato, lato)
        pm.fill(QColor("#d0d0d0"))
        QPixmapCache.insert(chiave, pm)
    return pm


def miniatura(cartella_dati: Path, percorso: str | None, lato: int = LATO_MINIATURA) -> QPixmap:
    """Miniatura quadrata dalla copertina locale, in cache; segnaposto se manca."""
    if not percorso:
        return segnaposto(lato)
    chiave = f"{lato}:{percorso}"
    pm = QPixmapCache.find(chiave)
    if pm is not None and not pm.isNull():
        return pm
    origine = QPixmap(str(cartella_dati / percorso))
    if origine.isNull():
        return segnaposto(lato)
    pm = origine.scaled(lato, lato, Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation)
    QPixmapCache.insert(chiave, pm)
    return pm


class ModelloElenco(QAbstractTableModel):
    COLONNE = ["", "Artista", "Titolo", "Anno", "Formato", "Scaffale", "Discogs"]

    def __init__(self, cartella_dati: Path, genitore=None):
        super().__init__(genitore)
        self.cartella_dati = Path(cartella_dati)
        self._righe: list[sqlite3.Row] = []

    def imposta_righe(self, righe: list[sqlite3.Row]) -> None:
        self.beginResetModel()
        self._righe = list(righe)
        self.endResetModel()

    def rowCount(self, genitore=QModelIndex()) -> int:
        return 0 if genitore.isValid() else len(self._righe)

    def columnCount(self, genitore=QModelIndex()) -> int:
        return 0 if genitore.isValid() else len(self.COLONNE)

    def headerData(self, sezione, orientamento, ruolo=Qt.ItemDataRole.DisplayRole):
        if orientamento == Qt.Orientation.Horizontal and ruolo == Qt.ItemDataRole.DisplayRole:
            return self.COLONNE[sezione]
        return None

    def copia_id(self, riga: int) -> int:
        return self._righe[riga]["copia_id"]

    def release_id(self, riga: int) -> int:
        return self._righe[riga]["release_id"]

    def riga_di(self, copia_id: int) -> int | None:
        for i, r in enumerate(self._righe):
            if r["copia_id"] == copia_id:
                return i
        return None

    def data(self, indice, ruolo=Qt.ItemDataRole.DisplayRole):
        if not indice.isValid():
            return None
        r = self._righe[indice.row()]
        col = indice.column()
        if ruolo == Qt.ItemDataRole.DisplayRole:
            if col == 1:
                return r["artisti_testo"]
            if col == 2:
                return r["titolo"]
            if col == 3:
                return str(r["anno"]) if r["anno"] else ""
            if col == 4:
                return etichetta_formato(r["formato"] or "")
            if col == 5:
                return r["scaffale"] or ""
            if col == 6:
                return etichetta_stato(r["stato_discogs"])
            return None
        if ruolo == Qt.ItemDataRole.DecorationRole and col == 0:
            return miniatura(self.cartella_dati, r["percorso_copertina"])
        if ruolo == Qt.ItemDataRole.ToolTipRole and col == 6 and r["stato_discogs"] == "errore":
            return r["errore_discogs"]
        if ruolo == Qt.ItemDataRole.UserRole:
            return r["copia_id"]
        return None
