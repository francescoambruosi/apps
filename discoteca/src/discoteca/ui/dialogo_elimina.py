"""Scelta fra eliminazione solo locale e anche da Discogs."""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

TESTO = ("Vuoi eliminare il disco solo dal catalogo locale o anche dalla tua collezione Discogs? "
         "In locale finisce nel cestino e puoi recuperarlo.")


def chiedi_eliminazione(genitore, ha_istanza_discogs: bool) -> str | None:
    box = QMessageBox(genitore)
    box.setWindowTitle("Elimina disco")
    box.setIcon(QMessageBox.Icon.Question)
    box.setText(TESTO if ha_istanza_discogs else "Vuoi spostare il disco nel cestino? Potrai recuperarlo.")
    locale = box.addButton("Elimina solo in locale", QMessageBox.ButtonRole.AcceptRole)
    discogs = box.addButton("Elimina anche da Discogs", QMessageBox.ButtonRole.DestructiveRole) \
        if ha_istanza_discogs else None
    annulla = box.addButton("Annulla", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(annulla)
    box.exec()
    premuto = box.clickedButton()
    if premuto is locale:
        return "locale"
    if discogs is not None and premuto is discogs:
        return "anche_discogs"
    return None
