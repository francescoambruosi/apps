"""Impostazioni: token Discogs, verifica dell'account, cartella per i nuovi dischi."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout,
)

from discoteca.config import Config
from discoteca.fonti.discogs import ClientDiscogs
from discoteca.ui.lavoratore import esegui

AIUTO = ("Il token si crea su discogs.com → Impostazioni → Sviluppatori. "
         "Viene salvato in chiaro nel file di configurazione di questo computer.")
CARTELLA_TUTTI = 0  # "All" su Discogs: non accetta aggiunte


def client_da_config(c: Config) -> ClientDiscogs | None:
    """Il client Discogs, oppure None se mancano token o utente (Discogs disattivato)."""
    if not c.token_discogs or not c.utente_discogs:
        return None
    return ClientDiscogs(c.token_discogs, c.utente_discogs)


class DialogoImpostazioni(QDialog):
    def __init__(self, config: Config, fabbrica_client=ClientDiscogs, genitore=None):
        super().__init__(genitore)
        self.setWindowTitle("Impostazioni")
        self.setMinimumWidth(520)
        self._fabbrica = fabbrica_client
        self._iniziale = config
        self._verificato: str | None = config.token_discogs if config.utente_discogs else None
        self._verifica_n = 0
        self._in_verifica = False

        lay = QVBoxLayout(self)
        f = QFormLayout()
        riga = QHBoxLayout()
        self.token = QLineEdit(config.token_discogs)
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        self.token.setPlaceholderText("Token personale di Discogs")
        self.pulsante_mostra = QPushButton("Mostra")
        self.pulsante_mostra.setCheckable(True)
        self.pulsante_mostra.toggled.connect(self._mostra)
        self.pulsante_verifica = QPushButton("Verifica")
        self.pulsante_verifica.clicked.connect(self.verifica)
        for w in (self.token, self.pulsante_mostra, self.pulsante_verifica):
            riga.addWidget(w)
        f.addRow("Token Discogs", riga)
        self.esito = QLabel()
        self.esito.setWordWrap(True)
        f.addRow("", self.esito)
        self.utente = QLineEdit(config.utente_discogs)
        self.utente.setReadOnly(True)
        f.addRow("Utente", self.utente)
        self.cartella = QComboBox()
        if config.utente_discogs:
            self.cartella.addItem(f"Cartella {config.cartella_nuovi}", config.cartella_nuovi)
        f.addRow("Cartella per i nuovi dischi", self.cartella)
        lay.addLayout(f)
        aiuto = QLabel(AIUTO)
        aiuto.setWordWrap(True)
        aiuto.setStyleSheet("color: #555;")
        lay.addWidget(aiuto)

        pulsanti = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.pulsante_salva = pulsanti.button(QDialogButtonBox.StandardButton.Save)
        self.pulsante_salva.setText("Salva")
        pulsanti.button(QDialogButtonBox.StandardButton.Cancel).setText("Annulla")
        pulsanti.accepted.connect(self.accept)
        pulsanti.rejected.connect(self.reject)
        lay.addWidget(pulsanti)

        self.token.textChanged.connect(self._aggiorna)
        self._aggiorna()

    def _mostra(self, visibile: bool) -> None:
        self.token.setEchoMode(QLineEdit.EchoMode.Normal if visibile else QLineEdit.EchoMode.Password)
        self.pulsante_mostra.setText("Nascondi" if visibile else "Mostra")

    def _token(self) -> str:
        return self.token.text().strip()

    def _aggiorna(self) -> None:
        t = self._token()
        ok = not self._in_verifica and (t == "" or t == self._verificato)
        self.pulsante_salva.setEnabled(ok)
        self.pulsante_verifica.setEnabled(bool(t) and not self._in_verifica)
        if t == "":
            self.esito.setText("Senza token Discogs resta disattivato: puoi usare MusicBrainz "
                               "e l'inserimento manuale.")

    def in_verifica(self) -> bool:
        return self._in_verifica

    def verifica(self) -> None:
        token = self._token()
        if not token:
            return
        self._verifica_n += 1
        n = self._verifica_n
        self._in_verifica = True
        self.esito.setText("Verifica in corso…")
        self._aggiorna()
        fabbrica = self._fabbrica

        def lavoro():
            utente = fabbrica(token, "").identita()["username"]
            cartelle = fabbrica(token, utente).cartelle().get("folders", [])
            return utente, cartelle

        j = esegui(lavoro)
        j.finito.connect(lambda v: self._verificata(n, token, *v))
        j.fallito.connect(lambda m: self._fallita(n, m))

    def _verificata(self, n: int, token: str, utente: str, cartelle: list[dict]) -> None:
        if n != self._verifica_n:
            return
        self._in_verifica = False
        self._verificato = token
        self.utente.setText(utente)
        self.esito.setText(f"Collegato come {utente}")
        scelta = self.cartella.currentData() or self._iniziale.cartella_nuovi or 1
        self.cartella.clear()
        for c in cartelle:
            if c.get("id") != CARTELLA_TUTTI:
                self.cartella.addItem(c.get("name", f"Cartella {c.get('id')}"), c.get("id"))
        i = self.cartella.findData(scelta)
        self.cartella.setCurrentIndex(i if i >= 0 else max(self.cartella.findData(1), 0))
        self._aggiorna()

    def _fallita(self, n: int, messaggio: str) -> None:
        if n != self._verifica_n:
            return
        self._in_verifica = False
        self._verificato = None
        if "401" in messaggio:
            messaggio = "token non valido (Discogs 401): controllalo o creane uno nuovo"
        self.esito.setText(f"Verifica non riuscita: {messaggio}")
        self._aggiorna()

    def config_risultante(self) -> Config:
        token = self._token()
        if not token:
            return Config("", "", self.cartella.currentData() or 1)
        return Config(self.utente.text().strip(), token, self.cartella.currentData() or 1)
