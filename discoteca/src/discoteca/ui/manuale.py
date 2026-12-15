"""Inserimento manuale di un disco che non si trova né su Discogs né su MusicBrainz."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QPlainTextEdit, QSpinBox,
    QVBoxLayout,
)

from discoteca.modelli import ArtistaRif, EtichettaRif, Formato, Identificativo, ReleaseDati
from discoteca.ui.testi import FORMATI_FILTRO


class DialogoManuale(QDialog):
    def __init__(self, genitore=None, codice: str = ""):
        super().__init__(genitore)
        self.setWindowTitle("Inserisci a mano")
        lay = QVBoxLayout(self)
        f = QFormLayout()
        self.titolo = QLineEdit()
        self.artista = QLineEdit()
        self.anno = QSpinBox()
        self.anno.setRange(0, 2100)
        self.anno.setSpecialValueText("—")
        self.formato = QComboBox()
        self.formato.setEditable(True)
        self.formato.addItems(FORMATI_FILTRO)
        self.formato.setCurrentText("CD")
        self.descrizioni = QLineEdit()
        self.descrizioni.setPlaceholderText("es. Album, Stereo")
        self.etichetta = QLineEdit()
        self.catno = QLineEdit()
        self.codice = QLineEdit(codice)
        self.note = QPlainTextEdit()
        self.note.setFixedHeight(70)
        for nome, w in (("Titolo *", self.titolo), ("Artista *", self.artista), ("Anno", self.anno),
                        ("Formato", self.formato), ("Descrizioni del formato", self.descrizioni),
                        ("Etichetta", self.etichetta), ("N. catalogo", self.catno),
                        ("Codice a barre", self.codice), ("Note di stampa", self.note)):
            f.addRow(nome, w)
        lay.addLayout(f)
        pulsanti = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.pulsante_avanti = pulsanti.button(QDialogButtonBox.StandardButton.Ok)
        self.pulsante_avanti.setText("Avanti")
        pulsanti.button(QDialogButtonBox.StandardButton.Cancel).setText("Annulla")
        pulsanti.accepted.connect(self.accept)
        pulsanti.rejected.connect(self.reject)
        lay.addWidget(pulsanti)
        self.titolo.textChanged.connect(self._aggiorna)
        self.artista.textChanged.connect(self._aggiorna)
        self._aggiorna()

    def _aggiorna(self) -> None:
        self.pulsante_avanti.setEnabled(bool(self.titolo.text().strip() and self.artista.text().strip()))

    def accept(self) -> None:
        if self.pulsante_avanti.isEnabled():
            super().accept()

    def release(self) -> ReleaseDati:
        descrizioni = [d.strip() for d in self.descrizioni.text().split(",") if d.strip()]
        etichetta, catno = self.etichetta.text().strip(), self.catno.text().strip()
        codice = self.codice.text().strip()
        return ReleaseDati(
            titolo=self.titolo.text().strip(),
            artisti=[ArtistaRif(self.artista.text().strip())],
            anno=self.anno.value() or None,
            note=self.note.toPlainText().strip() or None,
            etichette=[EtichettaRif(etichetta, catno=catno)] if etichetta or catno else [],
            formati=[Formato(self.formato.currentText().strip() or "CD", descrizioni=descrizioni)],
            identificativi=[Identificativo("Barcode", codice)] if codice else [],
            fonte="manuale",
        )
