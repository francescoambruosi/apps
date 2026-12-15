import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap

from aiuti import nuova_copia
from discoteca.db.repository import cerca_copie, imposta_percorso_immagine
from discoteca.ui.modello_elenco import ModelloElenco


def test_righe_e_colonne(qapp, archivio):
    db = archivio.connessione()
    nuova_copia(db, "A", "Zeta", "Cassette", "da_inviare")
    nuova_copia(db, "B", "Alfa", "CD", "errore")
    nuova_copia(db, "C", "Beta", "Vinyl")
    db.execute("update copia set errore_discogs='Discogs 500: giù' where stato_discogs='errore'")
    m = ModelloElenco(archivio.cartella_dati)
    m.imposta_righe(cerca_copie(db))
    assert m.rowCount() == 3 and m.columnCount() == 7
    testi = [[m.data(m.index(r, c)) for c in range(1, 7)] for r in range(3)]
    assert testi[0][:2] == ["Alfa", "B"] and testi[0][5] == "Errore invio"
    riga_cassetta = next(t for t in testi if t[1] == "A")
    assert riga_cassetta[3] == "Cassetta" and riga_cassetta[5] == "Da inviare"
    assert m.data(m.index(0, 6), Qt.ItemDataRole.ToolTipRole) == "Discogs 500: giù"
    assert m.data(m.index(0, 3)) == ""  # anno assente
    assert m.headerData(1, Qt.Orientation.Horizontal) == "Artista"
    assert m.copia_id(0) == cerca_copie(db)[0]["copia_id"]


def test_copertina_mancante_segnaposto(qapp, archivio):
    db = archivio.connessione()
    cid = nuova_copia(db)
    rid = db.execute("select release_id from copia where id=?", (cid,)).fetchone()[0]
    imposta_percorso_immagine(db, rid, "copertine/inesistente.jpg")
    m = ModelloElenco(archivio.cartella_dati)
    m.imposta_righe(cerca_copie(db))
    pm = m.data(m.index(0, 0), Qt.ItemDataRole.DecorationRole)
    assert isinstance(pm, QPixmap) and not pm.isNull() and (pm.width(), pm.height()) == (48, 48)


def test_copertina_presente(qapp, archivio):
    from PySide6.QtGui import QColor, QImage
    db = archivio.connessione()
    cid = nuova_copia(db)
    rid = db.execute("select release_id from copia where id=?", (cid,)).fetchone()[0]
    (archivio.cartella_dati / "copertine").mkdir()
    img = QImage(500, 500, QImage.Format.Format_RGB32); img.fill(QColor("blue"))
    img.save(str(archivio.cartella_dati / "copertine" / "1.jpg"))
    imposta_percorso_immagine(db, rid, "copertine/1.jpg")
    m = ModelloElenco(archivio.cartella_dati)
    m.imposta_righe(cerca_copie(db))
    pm = m.data(m.index(0, 0), Qt.ItemDataRole.DecorationRole)
    assert pm.toImage().pixelColor(24, 24).blue() > 200


def test_prestazioni_10000(qapp, archivio):
    db = archivio.connessione()
    from discoteca.db.repository import inserisci_copia, salva_release
    from discoteca.modelli import ArtistaRif, CopiaDati, Formato, ReleaseDati
    with db:
        for i in range(10_000):
            rid = salva_release(db, ReleaseDati(titolo=f"Album {i}", artisti=[ArtistaRif(f"Art {i % 500}")],
                                                formati=[Formato("CD")]))
            inserisci_copia(db, rid, CopiaDati(aggiunto_il="x"), "sincronizzato")
    m = ModelloElenco(archivio.cartella_dati)
    t = time.perf_counter()
    m.imposta_righe(cerca_copie(db))
    for r in range(50):
        for c in range(7):
            m.data(m.index(r, c)); m.data(m.index(r, c), Qt.ItemDataRole.DecorationRole)
    dt = time.perf_counter() - t
    print(f"ricarica 10000 + 50 righe visibili: {dt*1000:.0f} ms")
    assert m.rowCount() == 10_000 and dt < 0.3, dt
