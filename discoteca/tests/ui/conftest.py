"""Fixture per i test dell'interfaccia (Qt offscreen, senza pytest-qt)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from discoteca.archivio import Archivio


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def archivio(tmp_path):
    a = Archivio(tmp_path / "discoteca.sqlite", tmp_path)
    yield a
    a.chiudi_tutte()
