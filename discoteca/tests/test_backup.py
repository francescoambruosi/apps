from datetime import datetime, timedelta

from discoteca.db.connessione import apri_database
from discoteca.db.repository import cerca_copie, inserisci_copia, salva_release
from discoteca.modelli import CopiaDati, ReleaseDati
from discoteca.servizi.backup import backup_se_necessario


def test_backup(tmp_path):
    db_path = tmp_path / "discoteca.sqlite"
    conn = apri_database(db_path)
    with conn:
        inserisci_copia(conn, salva_release(conn, ReleaseDati(titolo="T")), CopiaDati(aggiunto_il="x"), "non_su_discogs")
    conn.close()
    cartella = tmp_path / "backup"
    t0 = datetime(2026, 12, 15, 10, 0, 0)
    primo = backup_se_necessario(db_path, cartella, adesso=t0)
    assert primo.name == "discoteca-20261215-100000.sqlite"
    assert backup_se_necessario(db_path, cartella, adesso=t0 + timedelta(hours=1)) is None
    assert backup_se_necessario(db_path, cartella, adesso=t0 + timedelta(hours=25)) is not None
    for i in range(12):
        backup_se_necessario(db_path, cartella, adesso=t0 + timedelta(days=2 + i))
    assert len(list(cartella.glob("discoteca-*.sqlite"))) == 10
    copia = apri_database(primo if primo.exists() else sorted(cartella.glob("*.sqlite"))[-1])
    assert len(cerca_copie(copia)) == 1


def test_database_inesistente(tmp_path):
    assert backup_se_necessario(tmp_path / "manca.sqlite", tmp_path / "b") is None
