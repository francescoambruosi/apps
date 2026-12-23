"""Musicisti di un disco ricavati dai crediti Discogs (elenco complessivo, non per traccia).

Discogs mette i crediti in due posti:
- `extraartists` del disco;
- `extraartists` di ogni traccia, anche dentro le sotto-tracce delle suite (`sub_tracks`).

In molti dischi i musicisti stanno solo nelle tracce, quindi si leggono entrambi i livelli
e si uniscono per artista. Discogs non distingue chi suona da chi lavora al disco: si
escludono i ruoli riconosciuti come non musicali (produzione, tecnica, grafica, scrittura…).
Nei casi dubbi il ruolo resta: meglio un nome in più che un musicista perso.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from discoteca.fonti.mappatura import pulisci_nome_artista


@dataclass
class Musicista:
    nome: str
    strumenti: list[str] = field(default_factory=list)


# Ruoli non musicali: parole riconosciute in qualsiasi punto del ruolo (confronto per parola
# intera, così "Recorder", il flauto dolce, non viene scambiato per "Recorded By").
_NON_MUSICALI = re.compile(
    r"\b("
    r"co-?produc\w*|produc\w*|executive|engineer\w*|mix\w*|master\w*|remaster\w*|lacquer|"
    r"design\w*|artwork|art|illustrat\w*|layout|graphics?|typography|lettering|painting|"
    r"photograph\w*|cover|sleeve|liner|notes|"
    r"management|manager|crew|a&r|copyright|legal|booking|coordinat\w*|"
    r"remix\w*|dj|edit\w*|compil\w*|"
    r"written|writer|songwriter|lyrics|words|compos\w*|arrang\w*|orchestrat\w*|"
    r"program\w*|sequenc\w*|technician|tape|authoring|transfer|restor\w*|"
    r"translat\w*|transcri\w*|supervis\w*|direct\w*|concept|creative|stylist|"
    r"marketing|promotion|publisher|licensed|manufactur\w*|distribut\w*|"
    r"recorded|recording|overdubbed"
    r")\b",
    re.IGNORECASE)

# Ruoli musicali che contengono una parola della lista sopra.
_ECCEZIONI = {"conductor", "musical director", "concertmaster", "performer", "performed by",
              "music director", "leader"}

# Traduzioni dei ruoli più comuni; gli altri restano col nome Discogs.
TRADUZIONI = {
    "vocals": "Voce", "lead vocals": "Voce solista", "backing vocals": "Cori", "voice": "Voce",
    "choir": "Coro", "chorus": "Coro", "rap": "Rap", "speech": "Voce recitante",
    "narrator": "Voce narrante", "featuring": "Ospite", "performer": "Interpreti",
    "guitar": "Chitarra", "acoustic guitar": "Chitarra acustica",
    "electric guitar": "Chitarra elettrica", "lead guitar": "Chitarra solista",
    "rhythm guitar": "Chitarra ritmica", "bass guitar": "Basso", "bass": "Basso",
    "electric bass": "Basso elettrico", "double bass": "Contrabbasso",
    "acoustic bass": "Basso acustico", "drums": "Batteria", "percussion": "Percussioni",
    "keyboards": "Tastiere", "piano": "Pianoforte", "electric piano": "Piano elettrico",
    "organ": "Organo", "hammond organ": "Organo Hammond", "synthesizer": "Sintetizzatore",
    "harpsichord": "Clavicembalo", "accordion": "Fisarmonica", "harmonica": "Armonica",
    "violin": "Violino", "viola": "Viola", "cello": "Violoncello", "strings": "Archi",
    "harp": "Arpa", "flute": "Flauto", "recorder": "Flauto dolce", "clarinet": "Clarinetto",
    "bass clarinet": "Clarinetto basso", "oboe": "Oboe", "bassoon": "Fagotto",
    "saxophone": "Sassofono", "alto saxophone": "Sax alto", "tenor saxophone": "Sax tenore",
    "soprano saxophone": "Sax soprano", "baritone saxophone": "Sax baritono",
    "trumpet": "Tromba", "flugelhorn": "Flicorno", "trombone": "Trombone",
    "french horn": "Corno", "horn": "Corno", "tuba": "Tuba", "horns": "Fiati",
    "brass": "Ottoni", "woodwind": "Legni", "vibraphone": "Vibrafono",
    "marimba": "Marimba", "xylophone": "Xilofono", "glockenspiel": "Glockenspiel",
    "congas": "Conga", "bongos": "Bongo", "tambourine": "Tamburello", "timpani": "Timpani",
    "handclaps": "Battimani", "whistling": "Fischio", "mandolin": "Mandolino",
    "banjo": "Banjo", "ukulele": "Ukulele", "sitar": "Sitar", "steel guitar": "Steel guitar",
    "pedal steel guitar": "Pedal steel", "turntables": "Giradischi", "scratches": "Scratch",
    "electronics": "Elettronica", "sampler": "Campionatore", "drum machine": "Drum machine",
    "conductor": "Direttore", "concertmaster": "Primo violino",
    "orchestra": "Orchestra", "ensemble": "Ensemble", "band": "Gruppo",
    "instruments": "Strumenti", "multi-instruments": "Polistrumentista",
}


def ruoli_di(testo: str) -> list[str]:
    """Divide un ruolo Discogs sulle virgole fuori dalle parentesi quadre e toglie i
    dettagli tra parentesi: 'Bass, Guitar [Lead, Rhythm]' → ['Bass', 'Guitar']."""
    parti, corrente, profondita = [], [], 0
    for ch in testo or "":
        if ch == "[":
            profondita += 1
        elif ch == "]":
            profondita = max(profondita - 1, 0)
        elif ch == "," and profondita == 0:
            parti.append("".join(corrente))
            corrente = []
            continue
        corrente.append(ch)
    parti.append("".join(corrente))
    ruoli = [re.sub(r"\[.*?\]", "", p).strip() for p in parti]
    return [r for r in ruoli if r]


def e_musicale(ruolo: str) -> bool:
    base = ruolo.strip().casefold()
    if base in _ECCEZIONI:
        return True
    if base.endswith((" by", "-by")):
        return False
    return not _NON_MUSICALI.search(base)


def _traduci(ruolo: str) -> str:
    return TRADUZIONI.get(ruolo.strip().casefold(), ruolo.strip())


def _crediti(j: dict):
    yield from j.get("extraartists") or []
    pila = list(j.get("tracklist") or [])
    while pila:
        t = pila.pop(0)
        yield from t.get("extraartists") or []
        pila[0:0] = t.get("sub_tracks") or []


def musicisti_da_discogs(j: dict) -> list[Musicista]:
    """Elenco complessivo, nell'ordine di prima comparsa, con gli strumenti senza doppioni."""
    per_chiave: dict[object, Musicista] = {}
    for credito in _crediti(j):
        nome = pulisci_nome_artista(credito.get("name") or "")
        strumenti = [_traduci(r) for r in ruoli_di(credito.get("role") or "") if e_musicale(r)]
        if not nome or not strumenti:
            continue
        chiave = credito.get("id") or nome.casefold()
        m = per_chiave.setdefault(chiave, Musicista(nome))
        for s in strumenti:
            if s not in m.strumenti:
                m.strumenti.append(s)
    return list(per_chiave.values())
