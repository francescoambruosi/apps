"""Punto d'ingresso per PyInstaller: avvia Discoteca come `python -m discoteca`."""
import sys

from discoteca.app import main

if __name__ == "__main__":
    sys.exit(main())
