from discoteca.db.repository import cerca_copie, inserisci_copia, salva_release
from discoteca.modelli import CopiaDati, ReleaseDati
from discoteca.servizi.copertine import salva_copertina


def test_salva_copertina_con_riduttore_finto(db, tmp_path):
    rid = salva_release(db, ReleaseDati(titolo="T"))
    inserisci_copia(db, rid, CopiaDati(aggiunto_il="x"), "non_su_discogs")
    rel = salva_copertina(db, rid, b"originale", tmp_path, riduttore=lambda d: b"RIDOTTA:" + d)
    assert rel == f"copertine/{rid}.jpg"
    assert (tmp_path / rel).read_bytes() == b"RIDOTTA:originale"
    assert cerca_copie(db)[0]["percorso_copertina"] == rel
