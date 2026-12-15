import threading

from discoteca.archivio import Archivio, avvia_archivio


def test_connessione_per_thread(tmp_path):
    a = Archivio(tmp_path / "d.sqlite", tmp_path)
    c1 = a.connessione()
    assert a.connessione() is c1
    altra = []
    t = threading.Thread(target=lambda: altra.append(a.connessione()))
    t.start(); t.join()
    assert altra[0] is not c1
    a.chiudi_tutte()


def test_avvia_archivio_crea_db_e_backup(tmp_path):
    a = avvia_archivio(tmp_path)
    assert (tmp_path / "discoteca.sqlite").exists()
    assert a.cartella_dati == tmp_path
    a.chiudi_tutte()
    avvia_archivio(tmp_path).chiudi_tutte()
    assert len(list((tmp_path / "backup").glob("discoteca-*.sqlite"))) == 1
