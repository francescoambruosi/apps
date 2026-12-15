"""Finestra "Nuovo disco": ricerca, scelta dell'edizione, dati della copia, salvataggio.

Pagina 1: ricerca e candidati. Pagina 2: riassunto dell'edizione e modulo della copia,
con "Salva", "Salva e nuovo" (Ctrl+Invio, tiene scaffale/stati/valuta) e "Indietro".

Il lettore ottico si comporta come una tastiera velocissima: digita il codice e preme
Invio. Per questo il focus resta sempre nel campo codice:
- Invio con un codice nuovo avvia la ricerca;
- Invio con lo stesso codice già cercato conferma l'edizione selezionata;
- a ricerca finita il testo del campo è selezionato, così la scansione successiva lo
  sostituisce invece di accodarsi.
Ogni ricerca ha un numero progressivo: i risultati di una ricerca superata sono ignorati.
"""
from __future__ import annotations

import logging

import requests
from PySide6.QtCore import QEvent, QEventLoop, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from discoteca.db.repository import adesso
from discoteca.fonti.discogs import USER_AGENT
from discoteca.fonti.mappatura import campi_da_json, release_da_musicbrainz
from discoteca.modelli import CopiaDati, ReleaseDati
from discoteca.servizi.coda_invio import elabora_coda
from discoteca.servizi.inserimento import (
    Candidato, EsitoRicerca, cerca_candidati, compatibile, dettaglio_candidato, salva_nuovo_disco,
)
from discoteca.ui.manuale import DialogoManuale
from discoteca.ui.lavoratore import esegui
from discoteca.ui.modello_elenco import segnaposto
from discoteca.ui.modulo_copia import ModuloCopia
from discoteca.ui.testi import etichetta_formato

log = logging.getLogger(__name__)

LATO_MINIATURA = 96
LATO_RIASSUNTO = 160
ATTESA_COPERTINA_MS = 10000
CAMPI_LOCALI = ("scaffale", "prezzo_pagato", "valuta", "data_acquisto", "luogo_acquisto")
VERDE = QColor("#d8f0d8")
GRIGIO = QColor("#e6e6e6")
NOMI_FONTE = {"discogs": "Discogs", "musicbrainz": "MusicBrainz"}


class _DiscogsAssente:
    """Al posto del client Discogs quando manca il token: nessun risultato, nessuna chiamata."""

    def cerca(self, **_):
        return []

    def release(self, _rid):
        raise RuntimeError("Discogs non configurato: aggiungi il token nelle impostazioni")


def scarica_http(url: str) -> bytes | None:
    """Scarica un'immagine pubblica (miniature dei candidati). None se non riesce."""
    try:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=15)
    except requests.RequestException:
        return None
    return r.content if r.status_code < 400 else None


class FinestraNuovoDisco(QDialog):
    edizione_scelta = Signal(object)
    disco_salvato = Signal(int)
    coda_elaborata = Signal(object)

    def __init__(self, archivio, discogs, mb, genitore=None, *, solo_scelta: bool = False,
                 cartella_nuovi: int = 1, scarica_immagine=scarica_http):
        super().__init__(genitore)
        self.setWindowTitle("Nuovo disco")
        self.resize(760, 640)
        self.archivio = archivio
        self.discogs = discogs if discogs is not None else _DiscogsAssente()
        self.mb = mb
        self.solo_scelta = solo_scelta
        self.cartella_nuovi = cartella_nuovi
        self._scarica_immagine = scarica_immagine

        self._ricerca_n = 0
        self._in_corso: int | None = None
        self._codice_cercato: str | None = None
        self._candidati: list[Candidato] = []
        self._dettagli: dict[tuple[str, str], ReleaseDati] = {}
        self._scelta_n = 0
        self.ultimo_esito: EsitoRicerca | None = None
        self.release_scelta: ReleaseDati | None = None
        self._sessione: dict = {}
        self._copertina: bytes | None = None
        self._copertina_pronta = True
        self._copertina_n = 0
        self.dialogo_manuale: DialogoManuale | None = None

        self._costruisci()
        QTimer.singleShot(0, self.codice.setFocus)

    # --- costruzione ---------------------------------------------------------
    def _costruisci(self) -> None:
        esterno = QVBoxLayout(self)
        self.pagine = QStackedWidget()
        esterno.addWidget(self.pagine)
        pagina = QWidget()
        lay = QVBoxLayout(pagina)
        lay.setContentsMargins(0, 0, 0, 0)
        modulo = QFormLayout()
        self.codice = QLineEdit()
        self.codice.setPlaceholderText("Scansiona o digita il codice e premi Invio")
        self.codice.installEventFilter(self)
        modulo.addRow("Codice a barre", self.codice)
        riga = QHBoxLayout()
        self.testo = QLineEdit()
        self.testo.setPlaceholderText("es. 7243 8 55229 2 5 oppure Radiohead OK Computer")
        self.testo.returnPressed.connect(self._cerca_testo)
        self.pulsante_cerca = self._pulsante("Cerca", self._cerca_testo)
        riga.addWidget(self.testo)
        riga.addWidget(self.pulsante_cerca)
        modulo.addRow("N. catalogo o artista e titolo", riga)
        lay.addLayout(modulo)

        self.avviso = QLabel()
        self.avviso.setWordWrap(True)
        self.avviso.setStyleSheet("background: #fff3b0; padding: 6px; border-radius: 4px;")
        self.avviso.hide()
        lay.addWidget(self.avviso)

        self.stato = QLabel()
        lay.addWidget(self.stato)

        self.lista = QListWidget()
        self.lista.setIconSize(QSize(LATO_MINIATURA, LATO_MINIATURA))
        self.lista.setSpacing(2)
        self.lista.itemActivated.connect(lambda _: self.usa_selezionata())
        lay.addWidget(self.lista, 1)

        gruppo = QGroupBox("Confronta con il mio disco")
        g = QHBoxLayout(gruppo)
        self.matrice = QLineEdit()
        self.matrice.setPlaceholderText("Matrice incisa o stampata vicino al centro")
        self.paese = QLineEdit()
        self.paese.setPlaceholderText("Paese")
        self.pulsante_confronta = self._pulsante(
            "Confronta", lambda: self.confronta(self.matrice.text(), self.paese.text()))
        g.addWidget(QLabel("Matrice"))
        g.addWidget(self.matrice, 2)
        g.addWidget(QLabel("Paese"))
        g.addWidget(self.paese, 1)
        g.addWidget(self.pulsante_confronta)
        lay.addWidget(gruppo)

        basso = QHBoxLayout()
        self.pulsante_manuale = self._pulsante("Non trovato: inserisci a mano", self._manuale)
        self.pulsante_usa = self._pulsante("Usa questa edizione", self.usa_selezionata)
        self.pulsante_usa.setEnabled(False)
        basso.addWidget(self.pulsante_manuale)
        basso.addStretch(1)
        basso.addWidget(self.pulsante_usa)
        lay.addLayout(basso)
        self.pagine.addWidget(pagina)
        self.pagine.addWidget(self._pagina_copia())

    def _pagina_copia(self) -> QWidget:
        """Pagina 2: riassunto dell'edizione scelta e dati della mia copia."""
        pagina = QWidget()
        lay = QVBoxLayout(pagina)
        lay.setContentsMargins(0, 0, 0, 0)
        alto = QHBoxLayout()
        self.copertina = QLabel()
        self.copertina.setFixedSize(LATO_RIASSUNTO, LATO_RIASSUNTO)
        self.copertina.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.riassunto = QLabel()
        self.riassunto.setWordWrap(True)
        self.riassunto.setTextFormat(Qt.TextFormat.PlainText)
        alto.addWidget(self.copertina)
        alto.addWidget(self.riassunto, 1)
        lay.addLayout(alto)
        self.modulo = ModuloCopia()
        lay.addWidget(self.modulo, 1)
        basso = QHBoxLayout()
        self.pulsante_indietro = self._pulsante("Indietro", self._indietro)
        self.pulsante_salva_nuovo = self._pulsante("Salva e nuovo", self._salva_e_nuovo)
        self.pulsante_salva_nuovo.setToolTip("Ctrl+Invio")
        self.pulsante_salva = self._pulsante("Salva", self._salva_e_chiudi)
        basso.addWidget(self.pulsante_indietro)
        basso.addStretch(1)
        basso.addWidget(self.pulsante_salva_nuovo)
        basso.addWidget(self.pulsante_salva)
        lay.addLayout(basso)
        self.modulo.validita_cambiata.connect(self.pulsante_salva.setEnabled)
        # "Salva" risponde a Invio solo in questa pagina (in pagina 1 Invio è del campo codice).
        self.pagine.currentChanged.connect(lambda i: self.pulsante_salva.setDefault(i == 1))
        self.modulo.validita_cambiata.connect(self.pulsante_salva_nuovo.setEnabled)
        for tasto in ("Ctrl+Return", "Ctrl+Enter"):
            QShortcut(QKeySequence(tasto), pagina, self._salva_e_nuovo)
        return pagina

    def _pulsante(self, testo: str, azione) -> QPushButton:
        p = QPushButton(testo)
        # Niente pulsanti "predefiniti": Invio lo gestisce il campo codice (vedi sopra).
        p.setAutoDefault(False)
        p.setDefault(False)
        p.clicked.connect(azione)
        return p

    def eventFilter(self, oggetto, evento):
        # Invio nel campo codice è consumato qui: non deve arrivare al dialogo, dove dopo
        # la conferma "Salva" è già il pulsante predefinito della pagina 2.
        if oggetto is self.codice and evento.type() == QEvent.Type.KeyPress \
                and evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._invio_codice()
            return True
        # Frecce su/giù nel campo codice: scorrono i candidati senza togliere il focus.
        if oggetto is self.codice and evento.type() == QEvent.Type.KeyPress \
                and evento.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down) and self.lista.count():
            passo = -1 if evento.key() == Qt.Key.Key_Up else 1
            riga = min(max(self.lista.currentRow() + passo, 0), self.lista.count() - 1)
            self.lista.setCurrentRow(riga)
            return True
        return super().eventFilter(oggetto, evento)

    # --- ricerca -------------------------------------------------------------
    def _invio_codice(self) -> None:
        codice = self.codice.text().strip()
        if not codice:
            return
        if codice == self._codice_cercato and not self.in_ricerca() and self._candidati:
            self.usa_selezionata()
        else:
            self.avvia_ricerca(codice=codice)

    def _cerca_testo(self) -> None:
        testo = self.testo.text().strip()
        if testo:
            self.avvia_ricerca(testo=testo)

    def in_ricerca(self) -> bool:
        return self._in_corso is not None

    def avvia_ricerca(self, codice: str = "", testo: str = "") -> None:
        self._ricerca_n += 1
        n = self._ricerca_n
        self._in_corso = n
        self._codice_cercato = codice or None
        self.ultimo_esito = None
        self._mostra_candidati([])
        self.avviso.hide()
        self.stato.setText("Ricerca in corso…")
        archivio, discogs, mb = self.archivio, self.discogs, self.mb

        def lavoro():
            return cerca_candidati(archivio.connessione(), discogs, mb,
                                   codice=codice or None, testo=testo or None)

        j = esegui(lavoro)
        j.finito.connect(lambda esito: self._ricerca_finita(n, esito))
        j.fallito.connect(lambda msg: self._ricerca_fallita(n, msg))

    def _ricerca_finita(self, n: int, esito: EsitoRicerca) -> None:
        if n != self._ricerca_n:
            return  # ricerca superata da una più recente
        self._in_corso = None
        self.ultimo_esito = esito
        self._mostra_candidati(esito.candidati)
        avvisi = []
        if esito.copie_esistenti:
            k = len(esito.copie_esistenti)
            avvisi.append(f"Hai già questo disco ({k} {'copia' if k == 1 else 'copie'}). "
                          "Puoi comunque aggiungerne un'altra.")
        avvisi.extend(esito.avvisi)
        self._avvisa(avvisi)
        self.stato.setText(f"{len(esito.candidati)} edizioni trovate" if esito.candidati
                           else "Nessuna edizione trovata: prova con il numero di catalogo "
                                "o inserisci a mano")
        self.codice.selectAll()
        self._scarica_miniature(n)

    def _ricerca_fallita(self, n: int, messaggio: str) -> None:
        if n != self._ricerca_n:
            return
        self._in_corso = None
        self.stato.setText("")
        self._avvisa([f"Ricerca non riuscita: {messaggio}"])
        self.codice.selectAll()

    def _avvisa(self, righe: list[str]) -> None:
        self.avviso.setText("\n".join(righe))
        self.avviso.setVisible(bool(righe))

    def _mostra_candidati(self, candidati: list[Candidato]) -> None:
        self._candidati = list(candidati)
        self.lista.clear()
        icona = QIcon(segnaposto(LATO_MINIATURA))
        for c in self._candidati:
            artisti = f"{c.artisti_testo} — " if c.artisti_testo else ""
            dettagli = " · ".join(str(x) for x in (
                c.etichetta, c.catno, c.paese, c.anno, etichetta_formato(c.formato)) if x)
            voce = QListWidgetItem(icona, f"{artisti}{c.titolo}\n{dettagli}\n{NOMI_FONTE.get(c.fonte, c.fonte)}")
            self.lista.addItem(voce)
        if self._candidati:
            self.lista.setCurrentRow(0)
        self.pulsante_usa.setEnabled(bool(self._candidati))

    def candidati(self) -> list[Candidato]:
        return list(self._candidati)

    # --- miniature -------------------------------------------------------------
    def _scarica_miniature(self, n: int) -> None:
        urls = [(i, c.url_copertina) for i, c in enumerate(self._candidati) if c.url_copertina]
        if not urls:
            return
        scarica = self._scarica_immagine

        def lavoro(avanzamento):
            for i, url in urls:
                try:
                    dati = scarica(url)
                except Exception:  # noqa: BLE001 — una miniatura mancante non è un errore
                    dati = None
                if dati:
                    avanzamento((i, dati))

        j = esegui(lavoro)
        j.avanzamento.connect(lambda v: self._miniatura_pronta(n, *v))

    def _miniatura_pronta(self, n: int, indice: int, dati: bytes) -> None:
        if n != self._ricerca_n or indice >= self.lista.count():
            return
        pm = QPixmap()
        if pm.loadFromData(dati):
            self.lista.item(indice).setIcon(QIcon(pm.scaled(
                LATO_MINIATURA, LATO_MINIATURA, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)))

    # --- dettagli, confronto, scelta -----------------------------------------
    def _chiave(self, c: Candidato) -> tuple[str, str]:
        return (c.fonte, c.id_fonte)

    def _dettaglio_locale(self, c: Candidato) -> ReleaseDati | None:
        """Il dettaglio già noto senza rete (cache o MusicBrainz, che lo ha già)."""
        if self._chiave(c) in self._dettagli:
            return self._dettagli[self._chiave(c)]
        if c.fonte == "musicbrainz":
            r = release_da_musicbrainz(c.dati_fonte)
            self._dettagli[self._chiave(c)] = r
            return r
        return None

    def confronta(self, matrice: str, paese: str) -> list[bool]:
        """Scarica i dettagli mancanti (in background, con l'interfaccia viva), poi
        colora in verde le edizioni compatibili e in grigio le altre."""
        candidati = list(self._candidati)
        n = self._ricerca_n
        mancanti = [c for c in candidati if self._dettaglio_locale(c) is None]
        if mancanti:
            self.pulsante_confronta.setEnabled(False)
            self.stato.setText(f"Scarico i dettagli di {len(mancanti)} edizioni…")
            discogs, mb = self.discogs, self.mb
            esiti: dict = {}
            attesa = QEventLoop()

            def lavoro():
                trovati, errori = {}, []
                for c in mancanti:
                    try:
                        trovati[self._chiave(c)] = dettaglio_candidato(discogs, mb, c)
                    except Exception as e:  # noqa: BLE001 — si confronta con ciò che c'è
                        errori.append(str(e))
                return trovati, errori

            j = esegui(lavoro)
            j.finito.connect(lambda v: (esiti.update(v=v), attesa.quit()))
            j.fallito.connect(lambda m: (esiti.update(errore=m), attesa.quit()))
            attesa.exec()
            self.pulsante_confronta.setEnabled(True)
            trovati, errori = esiti.get("v", ({}, [esiti.get("errore", "")]))
            self._dettagli.update(trovati)
            if errori:
                self._avvisa([f"Dettagli non scaricati per {len(errori)} edizioni: {errori[0]}"])
        if n != self._ricerca_n:
            return []  # nel frattempo è partita un'altra ricerca
        risultato = []
        for i, c in enumerate(candidati):
            r = self._dettagli.get(self._chiave(c))
            ok = r is not None and compatibile(r, matrice, paese)
            risultato.append(ok)
            self.lista.item(i).setBackground(QBrush(VERDE if ok else GRIGIO))
        k = sum(risultato)
        self.stato.setText(f"{k} edizioni compatibili su {len(risultato)}")
        return risultato

    def usa_selezionata(self) -> None:
        riga = self.lista.currentRow()
        if riga < 0 or riga >= len(self._candidati):
            return
        c = self._candidati[riga]
        self._scelta_n += 1
        s = self._scelta_n
        r = self._dettaglio_locale(c)
        if r is not None:
            self._edizione_pronta(s, c, r)
            return
        self.pulsante_usa.setEnabled(False)
        self.stato.setText("Scarico i dettagli dell'edizione…")
        j = esegui(dettaglio_candidato, self.discogs, self.mb, c)
        j.finito.connect(lambda rel: self._edizione_pronta(s, c, rel))
        j.fallito.connect(lambda m: self._scelta_fallita(s, m))

    def _edizione_pronta(self, s: int, c: Candidato, r: ReleaseDati) -> None:
        self._dettagli[self._chiave(c)] = r
        self.pulsante_usa.setEnabled(bool(self._candidati))
        if s != self._scelta_n:
            return
        self.stato.setText("")
        self._usa_edizione(r)

    def _usa_edizione(self, r: ReleaseDati) -> None:
        self.release_scelta = r
        self.edizione_scelta.emit(r)
        if self.solo_scelta:
            self.accept()
            return
        self._mostra_pagina_copia(r)

    def _scelta_fallita(self, s: int, messaggio: str) -> None:
        self.pulsante_usa.setEnabled(bool(self._candidati))
        if s == self._scelta_n:
            self.stato.setText("")
            self._avvisa([f"Dettagli dell'edizione non scaricati: {messaggio}"])

    def _manuale(self) -> None:
        codice = self._codice_cercato or self.codice.text().strip()
        self.dialogo_manuale = DialogoManuale(self, codice=codice)
        dlg = self.dialogo_manuale
        dlg.accepted.connect(lambda: self._usa_edizione(dlg.release()))
        dlg.open()

    # --- pagina 2: la mia copia ---------------------------------------------
    def _mostra_pagina_copia(self, r: ReleaseDati) -> None:
        etichetta = r.etichette[0] if r.etichette else None
        righe = [f"{r.artisti_testo} — {r.titolo}" if r.artisti_testo else r.titolo,
                 " · ".join(str(x) for x in (
                     etichetta.nome if etichetta else "", etichetta.catno if etichetta else "",
                     r.paese, r.anno, etichetta_formato(r.formati[0].nome) if r.formati else "") if x),
                 {"discogs": "Discogs", "musicbrainz": "MusicBrainz"}.get(r.fonte, "Inserito a mano")]
        self.riassunto.setText("\n".join(righe))
        self.copertina.setPixmap(segnaposto(LATO_RIASSUNTO))
        valori = dict.fromkeys(self.modulo.valori())
        valori.update(self._sessione)
        self.modulo.imposta(valori)
        self.pagine.setCurrentIndex(1)
        self.modulo.supporto.setFocus()
        self._scarica_copertina(r)

    def _url_copertina(self, r: ReleaseDati) -> str | None:
        if r.immagini:
            primaria = [i for i in r.immagini if i.tipo == "primary"]
            return (primaria or r.immagini)[0].url or None
        if r.mbid and hasattr(self.mb, "url_copertina"):
            return self.mb.url_copertina(r.mbid)
        return None

    def _scarica_copertina(self, r: ReleaseDati) -> None:
        self._copertina_n += 1
        n = self._copertina_n
        self._copertina = None
        self._copertina_pronta = True
        url = self._url_copertina(r)
        if not url:
            return
        self._copertina_pronta = False
        scarica = self._scarica_immagine

        def lavoro():
            try:
                return scarica(url)
            except Exception:  # noqa: BLE001 — senza copertina si salva lo stesso
                return None

        j = esegui(lavoro)
        j.finito.connect(lambda dati: self._copertina_arrivata(n, dati))
        j.fallito.connect(lambda _: self._copertina_arrivata(n, None))

    def _copertina_arrivata(self, n: int, dati: bytes | None) -> None:
        if n != self._copertina_n:
            return
        self._copertina = dati
        self._copertina_pronta = True
        pm = QPixmap()
        if dati and pm.loadFromData(dati):
            self.copertina.setPixmap(pm.scaled(
                LATO_RIASSUNTO, LATO_RIASSUNTO, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))

    def _attendi_copertina(self, ms: int = ATTESA_COPERTINA_MS) -> None:
        """Se la copertina sta ancora arrivando, la aspetta un poco (interfaccia viva)."""
        if self._copertina_pronta:
            return
        attesa = QEventLoop()
        QTimer.singleShot(ms, attesa.quit)
        controllo = QTimer()
        controllo.timeout.connect(lambda: self._copertina_pronta and attesa.quit())
        controllo.start(30)
        attesa.exec()
        controllo.stop()

    def salva(self) -> int | None:
        """Salva la copia, poi avvia l'invio a Discogs in background. Restituisce copia_id."""
        r = self.release_scelta
        if r is None or not self.modulo.valido():
            return None
        self._attendi_copertina()
        v = self.modulo.valori()
        copia = CopiaDati(release_discogs_id=r.discogs_id, stato_supporto=v["stato_supporto"],
                          stato_copertina=v["stato_copertina"], note=v["note"],
                          valutazione=v["valutazione"], aggiunto_il=adesso())
        locali = {k: v[k] for k in CAMPI_LOCALI}
        cid = salva_nuovo_disco(self.archivio.connessione(), r, copia, locali,
                                self._copertina, self.archivio.cartella_dati)
        self._sessione = self.modulo.mantieni_per_sessione()
        self.disco_salvato.emit(cid)
        if r.discogs_id and not isinstance(self.discogs, _DiscogsAssente):
            self._invia_coda()
        return cid

    def _invia_coda(self) -> None:
        archivio, discogs, cartella = self.archivio, self.discogs, self.cartella_nuovi

        def lavoro():
            campi = campi_da_json(discogs.campi_collezione())
            return elabora_coda(archivio.connessione(), discogs, campi, cartella)

        j = esegui(lavoro)
        j.finito.connect(self.coda_elaborata.emit)
        j.fallito.connect(lambda m: log.warning("invio a Discogs rimandato: %s", m))

    def _salva_e_chiudi(self) -> None:
        if self.salva() is not None:
            self.accept()

    def _salva_e_nuovo(self) -> None:
        if self.pagine.currentIndex() != 1 or self.salva() is None:
            return
        self._ricomincia()

    def _ricomincia(self) -> None:
        self._ricerca_n += 1          # eventuali risultati in arrivo non valgono più
        self._in_corso = None
        self._codice_cercato = None
        self.ultimo_esito = None
        self.release_scelta = None
        self._mostra_candidati([])
        self.avviso.hide()
        self.stato.setText("")
        self.codice.clear()
        self.testo.clear()
        self.matrice.clear()
        self.paese.clear()
        self.pagine.setCurrentIndex(0)
        self.codice.setFocus()

    def _indietro(self) -> None:
        self.release_scelta = None
        self.pagine.setCurrentIndex(0)
        self.codice.setFocus()
        self.codice.selectAll()
