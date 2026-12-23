"""Finestra principale: filtri, elenco, scheda; menu Archivio; barra di stato.

I dialoghi modali e le domande all'utente passano da attributi di classe sostituibili
(classe_impostazioni, classe_nuovo_disco, classe_import, chiedi_si_no, chiedi_eliminazione,
scegli_file_salvataggio, salva_configurazione): così i test non aprono finestre bloccanti.
"""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QItemSelectionModel, QSettings, QSortFilterProxyModel, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView, QFileDialog, QHeaderView, QLabel, QMainWindow, QMessageBox, QPushButton,
    QSplitter, QTableView,
)

from discoteca.config import Config, salva_config
from discoteca.db.repository import aggiorna_copia, cartelle_usate, cerca_copie, leggi_copia
from discoteca.fonti.discogs import ClientDiscogs
from discoteca.fonti.mappatura import campi_da_json
from discoteca.fonti.musicbrainz import ClientMusicBrainz
from discoteca.servizi.coda_invio import accoda, conta_da_inviare, elabora_coda
from discoteca.servizi.copie import cambia_edizione, elimina_copia, ripristina_copia
from discoteca.servizi.export_csv import esporta_csv
from discoteca.ui.dialogo_elimina import chiedi_eliminazione
from discoteca.ui.dialogo_import import DialogoImport
from discoteca.ui.impostazioni import DialogoImpostazioni
from discoteca.ui.lavoratore import attendi_tutti, esegui
from discoteca.ui.modello_elenco import ModelloElenco
from discoteca.ui.modulo_copia import DialogoModifica
from discoteca.ui.nuovo_disco import FinestraNuovoDisco
from discoteca.ui.pannello_filtri import PannelloFiltri
from discoteca.ui.scheda import Scheda

log = logging.getLogger(__name__)

LARGHEZZE_INIZIALI = [220, 640, 520]
LARGHEZZE_COLONNE = {0: 56, 3: 52, 4: 80, 5: 72, 6: 110}  # copertina, anno, formato, scaffale, Discogs


def _chiedi_si_no(genitore, testo: str) -> bool:
    return QMessageBox.question(genitore, "Discoteca", testo) == QMessageBox.StandardButton.Yes


def _scegli_file_salvataggio(genitore) -> str:
    percorso, _ = QFileDialog.getSaveFileName(
        genitore, "Esporta CSV per Discogs", str(Path.home() / "discoteca_per_discogs.csv"),
        "File CSV (*.csv)")
    return percorso


class FinestraPrincipale(QMainWindow):
    classe_impostazioni = DialogoImpostazioni
    classe_nuovo_disco = FinestraNuovoDisco
    classe_import = DialogoImport
    chiedi_si_no = staticmethod(_chiedi_si_no)
    chiedi_eliminazione = staticmethod(chiedi_eliminazione)
    scegli_file_salvataggio = staticmethod(_scegli_file_salvataggio)
    salva_configurazione = staticmethod(salva_config)

    def __init__(self, archivio, config: Config, fabbrica_client=ClientDiscogs, mb=None):
        super().__init__()
        self.setWindowTitle("Discoteca")
        self.resize(1400, 860)
        self.archivio = archivio
        self.config = config
        self.fabbrica_client = fabbrica_client
        self.mb = mb if mb is not None else ClientMusicBrainz()
        self.client = self._crea_client()
        self._invio_in_corso = False
        self._dialogo_import: DialogoImport | None = None
        self._impostazioni = QSettings(str(Path(archivio.cartella_dati) / "interfaccia.ini"),
                                       QSettings.Format.IniFormat)
        self._costruisci()
        self.ricarica()
        QTimer.singleShot(0, self.avvio)

    # --- costruzione ---------------------------------------------------------
    def _costruisci(self) -> None:
        self.pannello = PannelloFiltri()
        self.modello = ModelloElenco(self.archivio.cartella_dati)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.modello)
        self.proxy.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.tabella = QTableView()
        self.tabella.setModel(self.proxy)
        self.tabella.setSortingEnabled(True)
        self.tabella.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabella.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabella.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabella.verticalHeader().hide()
        self.tabella.verticalHeader().setDefaultSectionSize(52)
        # Colonne corte a larghezza fissa, Artista e Titolo si dividono il resto
        # ("adatta al contenuto" con 10.000 righe sarebbe lento).
        intestazione = self.tabella.horizontalHeader()
        for colonna, larghezza in LARGHEZZE_COLONNE.items():
            intestazione.setSectionResizeMode(colonna, QHeaderView.ResizeMode.Interactive)
            self.tabella.setColumnWidth(colonna, larghezza)
        for colonna in (1, 2):
            intestazione.setSectionResizeMode(colonna, QHeaderView.ResizeMode.Stretch)
        self.tabella.selectionModel().currentRowChanged.connect(self._riga_cambiata)
        self.scheda = Scheda()

        self.divisore = QSplitter()
        for w in (self.pannello, self.tabella, self.scheda):
            self.divisore.addWidget(w)
        self.divisore.setSizes(LARGHEZZE_INIZIALI)
        stato = self._impostazioni.value("divisore")
        if stato is not None:
            self.divisore.restoreState(stato)
        self.setCentralWidget(self.divisore)

        # Dove cercare (Tutto, Artista, Musicista) resta quello scelto l'ultima volta.
        self.pannello.imposta_campo(self._impostazioni.value("ricerca/campo", "tutto"))
        self.pannello.filtri_cambiati.connect(lambda _: self.ricarica())
        self.scheda.modifica_richiesta.connect(self._modifica)
        self.scheda.elimina_richiesta.connect(self._elimina)
        self.scheda.cambia_edizione_richiesta.connect(self._cambia_edizione)
        self.scheda.ripristina_richiesta.connect(self._ripristina)

        menu = self.menuBar().addMenu("Archivio")
        self.azione_nuovo = self._azione(menu, "Nuovo disco…", self.nuovo_disco, QKeySequence.StandardKey.New)
        menu.addSeparator()
        self.azione_importa = self._azione(menu, "Importa collezione Discogs…",
                                           lambda: self.importa("Importa collezione Discogs"))
        self.azione_novita = self._azione(menu, "Controlla novità su Discogs…",
                                          lambda: self.importa("Controlla novità su Discogs"))
        self.azione_invia = self._azione(menu, "Invia ora a Discogs", self.invia_coda)
        self.azione_esporta = self._azione(menu, "Esporta CSV per Discogs…", self.esporta)
        menu.addSeparator()
        self.azione_impostazioni = self._azione(menu, "Impostazioni…", self.apri_impostazioni)
        self.azione_esci = self._azione(menu, "Esci", self.close, QKeySequence.StandardKey.Quit)

        self.stato_dischi = QLabel()
        self.stato_coda = QPushButton()
        self.stato_coda.setFlat(True)
        self.stato_coda.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stato_coda.setToolTip("Mostra i dischi da inviare")
        self.stato_coda.clicked.connect(self._filtra_da_inviare)
        self.statusBar().addWidget(self.stato_dischi)
        self.statusBar().addPermanentWidget(self.stato_coda)
        self._aggiorna_azioni_discogs()

    def _azione(self, menu, testo, slot, scorciatoia=None) -> QAction:
        a = QAction(testo, self)
        if scorciatoia is not None:
            a.setShortcut(scorciatoia)
        a.triggered.connect(lambda _=False: slot())
        menu.addAction(a)
        return a

    def _crea_client(self):
        c = self.config
        if not c.token_discogs or not c.utente_discogs:
            return None
        return self.fabbrica_client(c.token_discogs, c.utente_discogs)

    def _aggiorna_azioni_discogs(self) -> None:
        attivo = self.client is not None
        for a in (self.azione_importa, self.azione_novita, self.azione_invia):
            a.setEnabled(attivo)

    # --- avvio ---------------------------------------------------------------
    def avvio(self) -> None:
        if self.client is None:
            self.apri_impostazioni()
            return
        conn = self.archivio.connessione()
        if conn.execute("select count(*) from copia").fetchone()[0] == 0:
            self._proponi_import()
        elif conta_da_inviare(conn):
            self.invia_coda()

    def _proponi_import(self) -> None:
        client = self.client

        def quanti():
            return client.pagina_collezione(1, per_pagina=1).get("pagination", {}).get("items")

        def chiedi(n):
            dischi = f"tuoi {n} dischi" if n else "tuoi dischi"
            if self.chiedi_si_no(self, f"La collezione locale è vuota. Vuoi importare i {dischi} da Discogs?"):
                self.importa("Importa collezione Discogs")

        j = esegui(quanti)
        j.finito.connect(chiedi)
        j.fallito.connect(lambda _: chiedi(None))

    # --- elenco --------------------------------------------------------------
    def copia_selezionata(self) -> int | None:
        indice = self.tabella.selectionModel().currentIndex()
        if not indice.isValid():
            return None
        return self.modello.copia_id(self.proxy.mapToSource(indice).row())

    def seleziona(self, copia_id: int) -> bool:
        riga = self.modello.riga_di(copia_id)
        if riga is None:
            return False
        indice = self.proxy.mapFromSource(self.modello.index(riga, 1))
        self.tabella.selectionModel().setCurrentIndex(
            indice, QItemSelectionModel.SelectionFlag.ClearAndSelect | QItemSelectionModel.SelectionFlag.Rows)
        self.tabella.scrollTo(indice)
        return True

    def ricarica(self) -> None:
        conn = self.archivio.connessione()
        scelta = self.copia_selezionata()
        self.pannello.imposta_cartelle(cartelle_usate(conn))
        righe = cerca_copie(conn, **self.pannello.filtri())
        self.tabella.selectionModel().blockSignals(True)
        self.modello.imposta_righe(righe)
        self.tabella.selectionModel().blockSignals(False)
        if scelta is not None and self.seleziona(scelta):
            self.scheda.mostra(conn, scelta, self.archivio.cartella_dati)
        else:
            self.tabella.selectionModel().clearCurrentIndex()
            self.scheda.svuota()
        n = len(righe)
        self.stato_dischi.setText(f"{n} {'disco' if n == 1 else 'dischi'}")
        self.aggiorna_coda()

    def aggiorna_coda(self) -> None:
        k = conta_da_inviare(self.archivio.connessione())
        self.stato_coda.setText(f"{k} da inviare a Discogs" if k else "")
        self.stato_coda.setVisible(bool(k))

    def _riga_cambiata(self, attuale, _precedente) -> None:
        cid = self.copia_selezionata()
        if cid is None:
            self.scheda.svuota()
        else:
            self.scheda.mostra(self.archivio.connessione(), cid, self.archivio.cartella_dati)

    def _filtra_da_inviare(self) -> None:
        i = self.pannello.stato.findData("da_inviare")
        if i >= 0:
            self.pannello.stato.setCurrentIndex(i)

    # --- azioni della scheda -------------------------------------------------
    def _modifica(self, cid: int) -> None:
        dlg = DialogoModifica(self.archivio.connessione(), cid, self)
        if dlg.exec():
            self.ricarica()
            self.invia_coda()

    def _elimina(self, cid: int) -> None:
        copia = leggi_copia(self.archivio.connessione(), cid)
        scelta = self.chiedi_eliminazione(self, copia["discogs_instance_id"] is not None)
        if scelta is None:
            return
        elimina_copia(self.archivio.connessione(), cid, anche_discogs=scelta == "anche_discogs")
        self.ricarica()
        if scelta == "anche_discogs":
            self.invia_coda()

    def _ripristina(self, cid: int) -> None:
        conn = self.archivio.connessione()
        ripristina_copia(conn, cid)
        copia = leggi_copia(conn, cid)
        discogs_id = conn.execute("select discogs_id from release where id=?",
                                  (copia["release_id"],)).fetchone()[0]
        if discogs_id and copia["stato_discogs"] == "non_su_discogs" \
                and self.chiedi_si_no(self, "Vuoi riaggiungerla alla collezione Discogs?"):
            with conn:
                aggiorna_copia(conn, cid, {"stato_discogs": "da_inviare", "discogs_instance_id": None})
                accoda(conn, cid, "aggiungi")
            self.ricarica()
            self.invia_coda()
        else:
            self.ricarica()

    def _cambia_edizione(self, cid: int) -> None:
        dlg = self.classe_nuovo_disco(self.archivio, self.client, self.mb, self, solo_scelta=True,
                                      cartella_nuovi=self.config.cartella_nuovi)
        dlg.setWindowTitle("Cambia edizione")
        dlg.edizione_scelta.connect(lambda r: self._edizione_cambiata(cid, r))
        dlg.open()

    def _edizione_cambiata(self, cid: int, r) -> None:
        cambia_edizione(self.archivio.connessione(), cid, r)
        self.ricarica()
        self.invia_coda()

    # --- menu ----------------------------------------------------------------
    def nuovo_disco(self) -> None:
        dlg = self.classe_nuovo_disco(self.archivio, self.client, self.mb, self,
                                      cartella_nuovi=self.config.cartella_nuovi)
        dlg.disco_salvato.connect(lambda cid: (self.ricarica(), self.seleziona(cid)))
        dlg.coda_elaborata.connect(lambda _: self.ricarica())
        dlg.open()

    def importa(self, titolo: str) -> None:
        if self.client is None:
            return
        if self._dialogo_import is not None and self._dialogo_import.in_corso():
            self._dialogo_import.raise_()
            return
        dlg = self.classe_import(self.archivio, self.client, titolo, self)
        self._dialogo_import = dlg
        dlg.concluso.connect(lambda _: self.ricarica())
        dlg.open()
        dlg.avvia()

    def invia_coda(self) -> None:
        if self.client is None or self._invio_in_corso:
            return
        if not conta_da_inviare(self.archivio.connessione()):
            self.aggiorna_coda()
            return
        self._invio_in_corso = True
        self.statusBar().showMessage("Invio a Discogs in corso…")
        archivio, client, cartella = self.archivio, self.client, self.config.cartella_nuovi

        def lavoro():
            campi = campi_da_json(client.campi_collezione())
            return elabora_coda(archivio.connessione(), client, campi, cartella)

        j = esegui(lavoro)
        j.finito.connect(self._coda_inviata)
        j.fallito.connect(self._coda_fallita)

    def _coda_inviata(self, esito) -> None:
        self._invio_in_corso = False
        testo = f"Inviati a Discogs: {esito.riuscite}"
        if esito.fallite:
            testo += f", non riusciti: {esito.fallite} (riproverò più tardi)"
        self.statusBar().showMessage(testo, 8000)
        self.ricarica()

    def _coda_fallita(self, messaggio: str) -> None:
        self._invio_in_corso = False
        self.statusBar().showMessage(f"Invio a Discogs non riuscito: {messaggio}", 8000)
        self.aggiorna_coda()

    def esporta(self) -> None:
        percorso = self.scegli_file_salvataggio(self)
        if not percorso:
            return
        n = esporta_csv(self.archivio.connessione(), Path(percorso))
        self.statusBar().showMessage(f"Esportate {n} righe in {percorso}", 8000)

    def apri_impostazioni(self) -> None:
        dlg = self.classe_impostazioni(self.config, fabbrica_client=self.fabbrica_client, genitore=self)
        if not dlg.exec():
            return
        self.config = dlg.config_risultante()
        self.salva_configurazione(self.config)
        self.client = self._crea_client()
        self._aggiorna_azioni_discogs()
        if self.client is not None:
            self.avvio()

    # --- chiusura ------------------------------------------------------------
    def closeEvent(self, evento) -> None:
        if self._dialogo_import is not None and self._dialogo_import.in_corso():
            self._dialogo_import.close()          # pausa ordinata dell'import
        self.statusBar().showMessage("Chiusura: attendo la fine dei lavori in corso…")
        attendi_tutti(30000)
        self._impostazioni.setValue("divisore", self.divisore.saveState())
        self._impostazioni.setValue("ricerca/campo", self.pannello.campo.currentData())
        self._impostazioni.sync()
        self.archivio.chiudi_tutte()
        super().closeEvent(evento)
