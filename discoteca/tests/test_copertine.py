import pytest

# In un container senza libEGL QtGui non si carica: i test vengono saltati qui
# e vanno eseguiti sul PC (Windows/macOS), dove PySide6 include le librerie.
QtGui = pytest.importorskip("PySide6.QtGui", exc_type=ImportError)
from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
QColor, QImage = QtGui.QColor, QtGui.QImage

from discoteca.servizi.copertine import riduci_copertina, salva_copertina
from discoteca.db.repository import cerca_copie, inserisci_copia, salva_release
from discoteca.modelli import CopiaDati, ReleaseDati


def png_di(l, a):
    img = QImage(l, a, QImage.Format.Format_RGB32)
    img.fill(QColor("red"))
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


@pytest.mark.parametrize("dim,atteso", [
    ((1200, 1200), (500, 500)),    # quadrata
    ((600, 1000), (330, 550)),     # verticale, tipo cassetta
    ((1000, 500), (500, 250)),     # larga
    ((300, 300), (300, 300)),      # piccola: nessun ingrandimento
])
def test_riduci(dim, atteso):
    out = riduci_copertina(png_di(*dim))
    img = QImage.fromData(out)
    assert (img.width(), img.height()) == atteso
    assert out[:2] == b"\xff\xd8"


def test_dati_non_validi():
    with pytest.raises(ValueError):
        riduci_copertina(b"non sono un'immagine")


def test_salva_copertina(db, tmp_path):
    rid = salva_release(db, ReleaseDati(titolo="T"))
    inserisci_copia(db, rid, CopiaDati(aggiunto_il="x"), "non_su_discogs")
    rel = salva_copertina(db, rid, png_di(800, 800), tmp_path)
    assert rel == f"copertine/{rid}.jpg"
    assert (tmp_path / rel).read_bytes()[:2] == b"\xff\xd8"
    assert cerca_copie(db)[0]["percorso_copertina"] == rel
