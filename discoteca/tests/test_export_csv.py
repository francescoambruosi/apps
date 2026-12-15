import csv

from conftest import carica_fixture
from discoteca.db.repository import aggiorna_copia, inserisci_copia, salva_release
from discoteca.fonti.mappatura import release_da_discogs
from discoteca.modelli import CopiaDati, ReleaseDati
from discoteca.servizi.export_csv import COLONNE_DISCOGS, esporta_csv


def test_export(db, tmp_path):
    rid = salva_release(db, release_da_discogs(carica_fixture("discogs_release_completa.json")))
    da_inviare = inserisci_copia(db, rid, CopiaDati(aggiunto_il="2026-12-15", stato_supporto="Mint (M)",
                                                    note="Città", valutazione=5, discogs_folder_id=1), "da_inviare")
    inserisci_copia(db, rid, CopiaDati(aggiunto_il="x"), "sincronizzato")
    nastro = salva_release(db, ReleaseDati(titolo="Nastro"))
    inserisci_copia(db, nastro, CopiaDati(aggiunto_il="x"), "non_su_discogs")
    cestinata = inserisci_copia(db, rid, CopiaDati(aggiunto_il="x"), "errore")
    aggiorna_copia(db, cestinata, {"eliminato_il": "2026-12-15"})

    f = tmp_path / "export.csv"
    assert esporta_csv(db, f) == 1
    righe = list(csv.reader(f.open(encoding="utf-8")))
    assert righe[0] == COLONNE_DISCOGS
    r = dict(zip(righe[0], righe[1]))
    assert r["release_id"] == "1234567" and r["Catalog#"] == "PL 31466"
    assert r["Artist"] == "Lucio Dalla & Francesco De Gregori" and r["Title"] == "Banana Republic"
    assert r["Format"] == "CD, Album, Reissue" and r["Rating"] == "5" and r["Released"] == "1979"
    assert r["Collection Media Condition"] == "Mint (M)" and r["Collection Notes"] == "Città"
    assert r["CollectionFolder"] == "1" and r["Date Added"] == "2026-12-15"
    assert esporta_csv(db, f, solo_non_sincronizzate=False) == 2
