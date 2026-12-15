"""Testi italiani dell'interfaccia. Nel database restano i valori Discogs."""
from __future__ import annotations

_FORMATI = {"Vinyl": "Vinile", "CD": "CD", "Cassette": "Cassetta"}
_STATI = {
    "sincronizzato": "Su Discogs",
    "da_inviare": "Da inviare",
    "da_rimuovere": "Da rimuovere",
    "errore": "Errore invio",
    "non_su_discogs": "Non su Discogs",
}
STATI_DISCOGS = list(_STATI)

SCALA_SUPPORTO = [
    "Mint (M)", "Near Mint (NM or M-)", "Very Good Plus (VG+)", "Very Good (VG)",
    "Good Plus (G+)", "Good (G)", "Fair (F)", "Poor (P)",
]
SCALA_COPERTINA = ["Generic", "No Cover"] + SCALA_SUPPORTO
FORMATI_FILTRO = ["Vinyl", "CD", "Cassette"]


def etichetta_formato(nome: str) -> str:
    return _FORMATI.get(nome, nome)


def etichetta_stato(stato: str) -> str:
    return _STATI.get(stato, stato)
