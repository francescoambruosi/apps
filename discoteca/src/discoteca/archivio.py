"""Accesso al database per l'interfaccia: una connessione SQLite per thread."""
from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

from discoteca.config import cartella_dati as cartella_dati_predefinita
from discoteca.db.connessione import apri_database
from discoteca.servizi.backup import backup_se_necessario


class Archivio:
    def __init__(self, percorso_db: Path, cartella_dati: Path):
        self.percorso_db = Path(percorso_db)
        self.cartella_dati = Path(cartella_dati)
        self._locale = threading.local()
        self._tutte: list[sqlite3.Connection] = []
        self._blocco = threading.Lock()

    def connessione(self) -> sqlite3.Connection:
        """La connessione del thread corrente (creata al primo uso)."""
        conn = getattr(self._locale, "conn", None)
        if conn is None:
            # Aperture in serie: su un database nuovo lo schema va creato una volta sola.
            with self._blocco:
                conn = apri_database(self.percorso_db)
                self._tutte.append(conn)
            self._locale.conn = conn
        return conn

    def chiudi_tutte(self) -> None:
        with self._blocco:
            for c in self._tutte:
                try:
                    c.close()
                except sqlite3.ProgrammingError:
                    pass  # chiusa da un altro thread: già inutilizzabile
            self._tutte.clear()
        self._locale = threading.local()


def avvia_archivio(cartella: Path | None = None) -> Archivio:
    """Backup del database (se serve) e apertura dell'archivio nella cartella dati."""
    cartella = Path(cartella) if cartella else cartella_dati_predefinita()
    cartella.mkdir(parents=True, exist_ok=True)
    db = cartella / "discoteca.sqlite"
    backup_se_necessario(db, cartella / "backup")
    archivio = Archivio(db, cartella)
    archivio.connessione()  # crea lo schema subito
    return archivio
