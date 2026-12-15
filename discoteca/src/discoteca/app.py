"""Avvio dell'applicazione: cartella dati, backup, archivio, finestra principale.

`python -m discoteca --verifica` controlla l'installazione senza aprire finestre: crea
(o apre) l'archivio nella cartella dati, importa tutti i moduli dell'interfaccia ed esce.
Gli script di avvio lo usano dopo l'installazione.
"""
from __future__ import annotations

import argparse
import logging
import sys

from discoteca.archivio import avvia_archivio
from discoteca.config import cartella_dati, carica_config

NOME = "Discoteca"


def _registro(cartella) -> None:
    logging.basicConfig(filename=str(cartella / "discoteca.log"), level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s", encoding="utf-8")


def verifica() -> int:
    archivio = avvia_archivio()
    import discoteca.ui.finestra_principale  # noqa: F401 — tutti i moduli Qt si importano
    n = archivio.connessione().execute("select count(*) from copia").fetchone()[0]
    archivio.chiudi_tutte()
    print(f"Discoteca pronta: {archivio.cartella_dati} ({n} dischi)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="discoteca", description="Catalogo di vinili, CD e cassette")
    parser.add_argument("--verifica", action="store_true",
                        help="controlla l'installazione e la cartella dati, senza aprire finestre")
    # parse_known_args: il Finder di macOS può aggiungere argomenti propri (-psn_…)
    args, _ = parser.parse_known_args(argv)
    if args.verifica:
        return verifica()

    from PySide6.QtWidgets import QApplication, QMessageBox

    from discoteca.ui.finestra_principale import FinestraPrincipale

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(NOME)
    cartella = cartella_dati()
    _registro(cartella)
    try:
        archivio = avvia_archivio(cartella)
        config = carica_config()
    except Exception as e:  # noqa: BLE001 — all'avvio l'utente deve vedere il motivo
        logging.exception("avvio non riuscito")
        QMessageBox.critical(None, NOME, f"Avvio non riuscito: {e}\n\nDettagli in {cartella / 'discoteca.log'}")
        return 1
    finestra = FinestraPrincipale(archivio, config)
    finestra.show()
    return app.exec()
