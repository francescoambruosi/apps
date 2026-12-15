"""Riduzione e salvataggio delle copertine (una sola versione, riquadro 500×550)."""
from __future__ import annotations

from pathlib import Path

from discoteca.db.repository import imposta_percorso_immagine


def riduci_copertina(dati: bytes, max_l: int = 500, max_a: int = 550, qualita: int = 85) -> bytes:
    """Riduce l'immagine dentro max_l×max_a mantenendo le proporzioni, senza ingrandire. JPEG."""
    # Import locale: QtGui richiede librerie grafiche che non servono al resto del nucleo.
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PySide6.QtGui import QImage

    img = QImage.fromData(dati)
    if img.isNull():
        raise ValueError("immagine non leggibile")
    if img.width() > max_l or img.height() > max_a:
        img = img.scaled(max_l, max_a, Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    if img.hasAlphaChannel():
        img = img.convertToFormat(QImage.Format.Format_RGB32)
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not img.save(buf, "JPEG", qualita):
        raise ValueError("salvataggio JPEG non riuscito")
    return bytes(ba)


def salva_copertina(conn, release_id: int, dati: bytes, cartella: Path,
                    riduttore=riduci_copertina) -> str:
    """Scrive copertine/<release_id>.jpg nella cartella dati e lo associa alla release."""
    relativo = f"copertine/{release_id}.jpg"
    destinazione = Path(cartella) / relativo
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    destinazione.write_bytes(riduttore(dati))
    imposta_percorso_immagine(conn, release_id, relativo)
    return relativo
