"""Ricerca per artista e per musicista."""
import pytest

from conftest import carica_fixture
from discoteca.db.connessione import VERSIONE_SCHEMA, apri_database
from discoteca.db.repository import cerca_copie, inserisci_copia, normalizza_nome, salva_release
from discoteca.fonti.mappatura import release_da_discogs
from discoteca.modelli import ArtistaRif, CopiaDati, Formato, ReleaseDati


def con_copia(db, r):
    rid = salva_release(db, r)
    inserisci_copia(db, rid, CopiaDati(aggiunto_il="x"), "sincronizzato")
    return rid


def disco(titolo, *artisti, tracce=()):
    from discoteca.modelli import Traccia
    return ReleaseDati(titolo=titolo, artisti=[ArtistaRif(a) for a in artisti], formati=[Formato("CD")],
                       tracce=[Traccia(str(i), t) for i, t in enumerate(tracce, 1)])


def titoli(righe):
    return sorted(r["titolo"] for r in righe)


@pytest.fixture
def archivio_prova(db):
    con_copia(db, disco("Kind Of Blue", "Miles Davis"))
    con_copia(db, disco("Davis Blues", "Altro Gruppo"))
    con_copia(db, disco("Senza Titolo", "Terzo", tracce=["Omaggio a Miles Davis"]))
    con_copia(db, release_da_discogs(carica_fixture("discogs_crediti.json")))
    return db


def test_normalizza_nome():
    assert normalizza_nome("Anané") == "anane"
    assert normalizza_nome("  Ed  O'Brien ") == "ed o brien"
    assert normalizza_nome("Mark De Clive-Lowe") == "mark de clive lowe"


def test_tutto_resta_la_ricerca_libera(archivio_prova):
    assert titoli(cerca_copie(archivio_prova, "davis")) == ["Davis Blues", "Kind Of Blue", "Senza Titolo"]


def test_artista_solo_artisti_principali(archivio_prova):
    assert titoli(cerca_copie(archivio_prova, "davis", campo="artista")) == ["Kind Of Blue"]
    assert titoli(cerca_copie(archivio_prova, "gruppo di prova", campo="artista")) == ["Disco Di Prova"]
    # Mario Rossi suona nel disco ma non ne è l'artista.
    assert cerca_copie(archivio_prova, "rossi", campo="artista") == []


def test_musicista_trova_i_dischi_in_cui_suona(archivio_prova):
    assert titoli(cerca_copie(archivio_prova, "mario rossi", campo="musicista")) == ["Disco Di Prova"]
    assert titoli(cerca_copie(archivio_prova, "rossi mario", campo="musicista")) == ["Disco Di Prova"]
    assert titoli(cerca_copie(archivio_prova, "ross", campo="musicista")) == ["Disco Di Prova"]
    # Il nome viene da Discogs senza il suffisso "(3)".
    assert titoli(cerca_copie(archivio_prova, "giulia verdi", campo="musicista")) == ["Disco Di Prova"]


def test_musicista_comprende_gli_artisti_principali(archivio_prova):
    assert titoli(cerca_copie(archivio_prova, "miles davis", campo="musicista")) == ["Kind Of Blue"]


def test_musicista_non_unisce_nomi_di_persone_diverse(archivio_prova):
    # Mario Rossi e Giulia Verdi suonano nello stesso disco, ma "Mario Verdi" non esiste.
    assert cerca_copie(archivio_prova, "mario verdi", campo="musicista") == []


def test_non_musicisti_esclusi(archivio_prova):
    assert cerca_copie(archivio_prova, "fotografo", campo="musicista") == []


def test_testo_vuoto_o_solo_simboli_non_filtra(archivio_prova):
    assert len(cerca_copie(archivio_prova, "", campo="musicista")) == 4
    assert len(cerca_copie(archivio_prova, ' " ', campo="artista")) == 4


def test_campo_sconosciuto_rifiutato(archivio_prova):
    with pytest.raises(ValueError):
        cerca_copie(archivio_prova, "x", campo="boh")


def test_risalvare_non_duplica(db):
    r = release_da_discogs(carica_fixture("discogs_crediti.json"))
    rid = salva_release(db, r)
    salva_release(db, r)
    n = db.execute("select count(*) from persona_release where release_id=?", (rid,)).fetchone()[0]
    assert n == 1 + 8   # un artista e otto musicisti


def test_database_esistente_aggiornato_all_apertura(tmp_path):
    p = tmp_path / "vecchio.sqlite"
    c = apri_database(p)
    with c:
        rid = salva_release(c, release_da_discogs(carica_fixture("discogs_crediti.json")))
        inserisci_copia(c, rid, CopiaDati(aggiunto_il="x"), "sincronizzato")
        # Riporta il database com'era nella versione 1, prima della ricerca per persona.
        c.execute("drop table persona_release")
        c.execute("delete from versione_schema where versione > 1")
    c.close()

    c = apri_database(p)
    assert c.execute("select max(versione) from versione_schema").fetchone()[0] == VERSIONE_SCHEMA == 2
    assert titoli(cerca_copie(c, "mario rossi", campo="musicista")) == ["Disco Di Prova"]
    c.close()
