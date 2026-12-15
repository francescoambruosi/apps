"""Strutture dati condivise tra fonti, database e servizi."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ArtistaRif:
    nome: str
    discogs_id: int | None = None
    ruolo: str = ""
    join: str = ""


@dataclass
class EtichettaRif:
    nome: str
    discogs_id: int | None = None
    catno: str = ""


@dataclass
class Formato:
    nome: str
    quantita: int = 1
    descrizioni: list[str] = field(default_factory=list)
    testo: str = ""


@dataclass
class Identificativo:
    tipo: str
    valore: str
    descrizione: str = ""


@dataclass
class Traccia:
    posizione: str
    titolo: str
    durata: str = ""
    tipo: str = "track"


@dataclass
class Immagine:
    tipo: str
    url: str
    larghezza: int = 0
    altezza: int = 0


@dataclass
class ReleaseDati:
    titolo: str
    artisti: list[ArtistaRif] = field(default_factory=list)
    anno: int | None = None
    paese: str | None = None
    note: str | None = None
    etichette: list[EtichettaRif] = field(default_factory=list)
    formati: list[Formato] = field(default_factory=list)
    identificativi: list[Identificativo] = field(default_factory=list)
    tracce: list[Traccia] = field(default_factory=list)
    generi: list[str] = field(default_factory=list)
    stili: list[str] = field(default_factory=list)
    immagini: list[Immagine] = field(default_factory=list)
    fonte: str = "manuale"
    json_fonte: str | None = None
    discogs_id: int | None = None
    discogs_master_id: int | None = None
    mbid: str | None = None

    @property
    def artisti_testo(self) -> str:
        """Nomi uniti con i separatori Discogs: 'A & B'."""
        parti = []
        for i, a in enumerate(self.artisti):
            parti.append(a.nome)
            if i < len(self.artisti) - 1:
                join = a.join.strip() or ","
                parti.append(", " if join == "," else f" {join} ")
        return "".join(parti)


@dataclass
class CopiaDati:
    release_discogs_id: int | None = None
    discogs_instance_id: int | None = None
    discogs_folder_id: int | None = None
    stato_supporto: str | None = None
    stato_copertina: str | None = None
    note: str | None = None
    valutazione: int | None = None
    aggiunto_il: str = ""


@dataclass
class CampiCollezione:
    """Id dei campi personalizzati della collezione Discogs dell'utente."""
    supporto: int | None = None
    copertina: int | None = None
    note: int | None = None
