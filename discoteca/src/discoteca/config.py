"""Percorsi dei dati utente e configurazione (config.json)."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path


@dataclass
class Config:
    utente_discogs: str = ""
    token_discogs: str = ""
    cartella_nuovi: int = 1  # "Uncategorized" su Discogs


def cartella_dati() -> Path:
    """Cartella dei dati: DISCOTECA_DATI se impostata, altrimenti quella standard del sistema."""
    if os.environ.get("DISCOTECA_DATI"):
        p = Path(os.environ["DISCOTECA_DATI"])
    else:
        from PySide6.QtCore import QStandardPaths
        p = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)) / "Discoteca"
    p.mkdir(parents=True, exist_ok=True)
    return p


def carica_config() -> Config:
    f = cartella_dati() / "config.json"
    if not f.exists():
        return Config()
    dati = json.loads(f.read_text(encoding="utf-8"))
    noti = {c.name for c in fields(Config)}
    return Config(**{k: v for k, v in dati.items() if k in noti})


def salva_config(c: Config) -> None:
    f = cartella_dati() / "config.json"
    f.write_text(json.dumps(asdict(c), ensure_ascii=False, indent=2), encoding="utf-8")
