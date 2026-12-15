"""Backup automatico del database (API di backup di SQLite)."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

FORMATO = "discoteca-%Y%m%d-%H%M%S.sqlite"


def _data_backup(p: Path) -> datetime | None:
    try:
        return datetime.strptime(p.name, FORMATO)
    except ValueError:
        return None


def backup_se_necessario(percorso_db: Path, cartella: Path, ore: int = 24, conserva: int = 10,
                         adesso: datetime | None = None) -> Path | None:
    """Crea un backup se l'ultimo ha più di `ore` ore; tiene solo gli ultimi `conserva`."""
    percorso_db, cartella = Path(percorso_db), Path(cartella)
    if not percorso_db.exists():
        return None
    adesso = adesso or datetime.now()
    cartella.mkdir(parents=True, exist_ok=True)
    esistenti = sorted((d, p) for p in cartella.glob("discoteca-*.sqlite") if (d := _data_backup(p)))
    if esistenti and adesso - esistenti[-1][0] < timedelta(hours=ore):
        return None
    destinazione = cartella / adesso.strftime(FORMATO)
    sorgente = sqlite3.connect(str(percorso_db))
    copia = sqlite3.connect(str(destinazione))
    try:
        sorgente.backup(copia)
    finally:
        copia.close()
        sorgente.close()
    esistenti.append((adesso, destinazione))
    for _, vecchio in esistenti[:-conserva]:
        vecchio.unlink()
    return destinazione
