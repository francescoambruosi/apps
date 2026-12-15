"""Normalizzazione e controllo dei codici a barre (EAN-8, UPC-A, EAN-13)."""
from __future__ import annotations


def normalizza_barcode(testo: str) -> str:
    """Tiene solo le cifre."""
    return "".join(c for c in testo if c.isdigit())


def varianti_barcode(testo: str) -> list[str]:
    """Forme equivalenti da cercare: la normalizzata per prima.

    UPC-A (12 cifre) ed EAN-13 con lo zero iniziale indicano lo stesso prodotto.
    """
    norm = normalizza_barcode(testo)
    if not norm:
        return []
    varianti = [norm]
    if len(norm) == 12:
        varianti.append("0" + norm)
    elif len(norm) == 13 and norm.startswith("0"):
        varianti.append(norm[1:])
    return varianti


def ean_valido(cifre: str) -> bool:
    """Verifica la cifra di controllo per lunghezze 8, 12 e 13."""
    if len(cifre) not in (8, 12, 13) or not cifre.isdigit():
        return False
    corpo, controllo = cifre[:-1], int(cifre[-1])
    # Pesi 3,1,3,1... partendo dalla cifra più a destra del corpo.
    somma = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(corpo)))
    return (10 - somma % 10) % 10 == controllo
