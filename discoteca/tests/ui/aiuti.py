"""Aiuti condivisi dai test dell'interfaccia."""
import json
from pathlib import Path

from discoteca.db.repository import inserisci_copia, salva_release
from discoteca.modelli import ArtistaRif, CopiaDati, Formato, Identificativo, ReleaseDati

FIXTURE = Path(__file__).parent.parent / "fixture"


def fixture(nome):
    return json.loads((FIXTURE / nome).read_text(encoding="utf-8"))


def nuova_copia(conn, titolo="Titolo", artista="Artista", formato="CD", stato="sincronizzato",
                discogs_id=None, barcode=None, **campi_copia):
    r = ReleaseDati(titolo=titolo, artisti=[ArtistaRif(artista)], formati=[Formato(formato)],
                    fonte="discogs" if discogs_id else "manuale", discogs_id=discogs_id,
                    json_fonte="{}")
    if barcode:
        r.identificativi.append(Identificativo("Barcode", barcode))
    with conn:
        rid = salva_release(conn, r)
        locali = {k: campi_copia.pop(k) for k in list(campi_copia)
                  if k in ("scaffale", "prezzo_pagato", "valuta", "data_acquisto", "luogo_acquisto")}
        return inserisci_copia(conn, rid, CopiaDati(aggiunto_il="2026-12-15", **campi_copia), stato, locali)


# --- client finti e attese per le finestre che lavorano in background ---------
import threading
import time

from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication

from discoteca.fonti.discogs import ErroreDiscogs

DETTAGLI = {1234567: "discogs_release_completa.json", 7654321: "discogs_release_minima.json"}


def risultato_discogs(rid=1234567, titolo="Artista Uno - Banana Republic", catno="DMM 1"):
    return {"id": rid, "type": "release", "title": titolo, "year": "1979", "country": "Italy",
            "format": ["Vinyl", "LP"], "label": ["Etichetta"], "catno": catno,
            "cover_image": f"https://i.discogs.com/{rid}.jpg"}


class DiscogsFinto:
    """Risponde per codice a barre (dizionario codice → risultati) o con `per_testo`."""

    def __init__(self, per_codice=None, per_testo=None, errore=False, attese=None):
        self.per_codice = per_codice or {}
        self.per_testo = per_testo or []
        self.errore = errore
        self.attese = attese or {}          # codice → threading.Event da aspettare
        self.ricerche, self.dettagli, self.aggiunte = [], [], []

    def cerca(self, barcode=None, catno=None, testo=None):
        self.ricerche.append({"barcode": barcode, "catno": catno, "testo": testo})
        if self.errore:
            raise ErroreDiscogs(500, "giù")
        if barcode in self.attese:
            self.attese[barcode].wait(5)
        if barcode:
            return list(self.per_codice.get(barcode, []))
        return list(self.per_testo)

    def release(self, rid):
        self.dettagli.append(rid)
        return fixture(DETTAGLI[rid])

    # usati dalla coda d'invio (Task 8)
    def aggiungi_a_collezione(self, release_id, cartella_id):
        self.aggiunte.append((release_id, cartella_id))
        return 900000 + len(self.aggiunte)

    def imposta_campo(self, *a):
        pass

    def aggiorna_istanza(self, *a, **kw):
        pass

    def campi_collezione(self):
        return fixture("discogs_campi.json")

    def scarica(self, url):
        raise ErroreDiscogs(404, "niente immagini nei test")


class MBFinto:
    def __init__(self, risultati=None):
        self.risultati = risultati or []
        self.ricerche = []
        self.ultimo_avviso = None

    def cerca_barcode(self, codice):
        self.ricerche.append(codice)
        return list(self.risultati)

    def url_copertina(self, mbid):
        return f"https://coverartarchive.org/release/{mbid}/front-500"


def png(larghezza=600, altezza=600):
    """Byte di un'immagine PNG vera, per le copertine dei test."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QColor, QImage
    img = QImage(larghezza, altezza, QImage.Format.Format_RGB32)
    img.fill(QColor("tomato"))
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


def senza_rete(url):
    """Scaricatore di immagini per i test: nessuna rete, nessuna immagine."""
    return None


def attendi(condizione, ms=5000):
    """Fa girare il ciclo eventi finché la condizione è vera (o scade il tempo)."""
    fine = time.monotonic() + ms / 1000
    while time.monotonic() < fine:
        QApplication.processEvents()
        if condizione():
            return True
        QThreadPool.globalInstance().waitForDone(20)
    QApplication.processEvents()
    return condizione()


def a_riposo():
    """Aspetta la fine dei lavori in background e consegna i loro segnali."""
    for _ in range(5):
        QApplication.processEvents()
        QThreadPool.globalInstance().waitForDone(5000)
    QApplication.processEvents()
