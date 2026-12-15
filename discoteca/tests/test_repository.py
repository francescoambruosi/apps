import time

import pytest

from conftest import carica_fixture
from discoteca.db.repository import (
    aggiorna_copia, carica_release, cerca_copie, copia_per_instance, copie_per_barcode,
    imposta_percorso_immagine, inserisci_copia, leggi_copia, release_per_discogs_id,
    release_senza_dettaglio, salva_release,
)
from discoteca.fonti.mappatura import release_da_discogs
from discoteca.modelli import ArtistaRif, CopiaDati, Formato, Identificativo, ReleaseDati


def release_con(titolo="Titolo", artisti=("Artista",), formato="CD", barcode=None,
                discogs_id=None, json_fonte="{}"):
    r = ReleaseDati(titolo=titolo, artisti=[ArtistaRif(a) for a in artisti],
                    formati=[Formato(formato)], fonte="discogs" if discogs_id else "manuale",
                    discogs_id=discogs_id, json_fonte=json_fonte)
    if barcode:
        r.identificativi.append(Identificativo("Barcode", barcode))
    return r


def copia_vuota(**kw):
    return CopiaDati(aggiunto_il="2026-12-15T10:00:00", **kw)


def test_salvataggio_ripetuto_non_duplica(db):
    r = release_da_discogs(carica_fixture("discogs_release_completa.json"))
    id1 = salva_release(db, r)
    id2 = salva_release(db, r)
    assert id1 == id2
    assert db.execute("select count(*) from traccia where release_id=?", (id1,)).fetchone()[0] == 3
    assert db.execute("select count(*) from ricerca_fts").fetchone()[0] == 1
    assert release_per_discogs_id(db, 1234567) == id1


def test_carica_release_rilegge_tutto(db):
    r = release_da_discogs(carica_fixture("discogs_release_completa.json"))
    rid = salva_release(db, r)
    letta = carica_release(db, rid)
    assert letta.titolo == r.titolo
    assert letta.artisti_testo == r.artisti_testo
    assert letta.formati == r.formati
    assert letta.tracce == r.tracce
    assert [e.catno for e in letta.etichette] == ["PL 31466", "PL 31466"]
    assert letta.identificativi == r.identificativi
    assert letta.generi == ["Rock", "Pop"]


def test_ricerca_senza_accenti(db):
    rid = salva_release(db, release_con(titolo="La città", artisti=["Franco Battiato"]))
    inserisci_copia(db, rid, copia_vuota(), "sincronizzato")
    assert [r["titolo"] for r in cerca_copie(db, "battiato citta")] == ["La città"]
    assert [r["titolo"] for r in cerca_copie(db, "BATTIATO")] == ["La città"]
    assert cerca_copie(db, "rossi") == []


def test_ricerca_testo_con_virgolette_non_rompe(db):
    rid = salva_release(db, release_con(titolo='Il "nuovo" disco'))
    inserisci_copia(db, rid, copia_vuota(), "sincronizzato")
    assert len(cerca_copie(db, '"nuovo')) == 1
    assert len(cerca_copie(db, "  ")) == 1


def test_barcode_varianti(db):
    rid = salva_release(db, release_con(barcode="0077774644024"))
    cid = inserisci_copia(db, rid, copia_vuota(), "sincronizzato")
    assert copie_per_barcode(db, "77774644024 ") == []  # 11 cifre: nessuna variante valida
    assert copie_per_barcode(db, "0 77774-64402 4") == [cid]


def test_filtro_formato_e_cestino(db):
    cd = inserisci_copia(db, salva_release(db, release_con(titolo="A", formato="CD")), copia_vuota(), "sincronizzato")
    mc = inserisci_copia(db, salva_release(db, release_con(titolo="B", formato="Cassette")), copia_vuota(), "sincronizzato")
    assert [r["copia_id"] for r in cerca_copie(db, formati=["Cassette"])] == [mc]
    aggiorna_copia(db, cd, {"eliminato_il": "2026-12-15"})
    assert [r["copia_id"] for r in cerca_copie(db)] == [mc]
    assert {r["copia_id"] for r in cerca_copie(db, includi_cestino=True)} == {cd, mc}


def test_filtro_stato_discogs_e_campi_riga(db):
    rid = salva_release(db, release_con(titolo="X", artisti=["Y"]))
    cid = inserisci_copia(db, rid, copia_vuota(), "non_su_discogs", {"scaffale": "S1"})
    righe = cerca_copie(db, stato_discogs="non_su_discogs")
    assert len(righe) == 1
    r = righe[0]
    assert (r["copia_id"], r["release_id"], r["artisti_testo"], r["titolo"], r["formato"],
            r["scaffale"], r["stato_discogs"], r["percorso_copertina"]) == \
        (cid, rid, "Y", "X", "CD", "S1", "non_su_discogs", None)
    assert cerca_copie(db, stato_discogs="sincronizzato") == []


def test_aggiorna_copia_rifiuta_colonne_sconosciute(db):
    cid = inserisci_copia(db, salva_release(db, release_con()), copia_vuota(), "sincronizzato")
    with pytest.raises(ValueError):
        aggiorna_copia(db, cid, {"id; drop table copia": 1})
    aggiorna_copia(db, cid, {"note": "ok"})
    assert leggi_copia(db, cid)["note"] == "ok"


def test_instance_dettaglio_e_immagine(db):
    rid = salva_release(db, release_con(discogs_id=5, json_fonte=None))
    cid = inserisci_copia(db, rid, copia_vuota(discogs_instance_id=99), "sincronizzato")
    assert copia_per_instance(db, 99) == cid
    assert copia_per_instance(db, 100) is None
    assert release_senza_dettaglio(db) == [5]
    imposta_percorso_immagine(db, rid, "copertine/1.jpg")
    assert cerca_copie(db)[0]["percorso_copertina"] == "copertine/1.jpg"


@pytest.mark.lento
def test_prestazioni_10000(db):
    for i in range(10_000):
        rid = salva_release(db, release_con(titolo=f"Album {i}", artisti=[f"Rossi {i % 300}" if i % 7 else f"Bianchi {i}"]))
        inserisci_copia(db, rid, copia_vuota(), "sincronizzato")
    db.commit()
    t = time.perf_counter(); risultati = cerca_copie(db, "ross"); dt1 = time.perf_counter() - t
    t = time.perf_counter(); tutti = cerca_copie(db); dt2 = time.perf_counter() - t
    assert len(tutti) == 10_000 and len(risultati) > 8000
    print(f"ricerca {dt1*1000:.0f} ms, elenco {dt2*1000:.0f} ms")
    assert dt1 < 0.2, dt1
    assert dt2 < 0.2, dt2


def test_ricerca_solo_punteggiatura_restituisce_tutto(db):
    for t in ("A", "B"):
        inserisci_copia(db, salva_release(db, release_con(titolo=t)), copia_vuota(), "sincronizzato")
    tutte = [r["copia_id"] for r in cerca_copie(db)]
    for q in ("*", "-", "(", " ^ "):
        assert [r["copia_id"] for r in cerca_copie(db, q)] == tutte


def test_filtro_cartella_e_cartelle_usate(db):
    from discoteca.db.repository import cartelle_usate
    a = inserisci_copia(db, salva_release(db, release_con(titolo="A")), copia_vuota(discogs_folder_id=1), "sincronizzato")
    b = inserisci_copia(db, salva_release(db, release_con(titolo="B")), copia_vuota(discogs_folder_id=5), "sincronizzato")
    inserisci_copia(db, salva_release(db, release_con(titolo="C")), copia_vuota(), "non_su_discogs")
    assert [r["copia_id"] for r in cerca_copie(db, cartella_discogs=5)] == [b]
    assert cartelle_usate(db) == [1, 5]
    assert cerca_copie(db, cartella_discogs=1)[0]["errore_discogs"] is None
