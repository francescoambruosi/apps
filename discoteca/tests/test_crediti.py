import json
from pathlib import Path

import pytest

from conftest import carica_fixture
from discoteca.fonti.crediti import Musicista, e_musicale, musicisti_da_discogs, ruoli_di


def test_ruoli_divisi_sulle_virgole_fuori_dalle_parentesi():
    assert ruoli_di("Producer [Produced By], Mixed By, Engineer [Engineered By]") == [
        "Producer", "Mixed By", "Engineer"]
    assert ruoli_di("Guitar [Lead, Rhythm]") == ["Guitar"]
    assert ruoli_di("") == []


@pytest.mark.parametrize("ruolo", ["Bass", "Vocals", "Backing Vocals", "Performer", "Featuring",
                                   "Conductor", "Concertmaster", "Strings", "Recorder", "Handclaps",
                                   "Drums", "Saxophone", "Orchestra", "Choir"])
def test_ruoli_musicali(ruolo):
    assert e_musicale(ruolo)


@pytest.mark.parametrize("ruolo", ["Producer", "Executive-Producer", "Co-producer", "Mixed By",
                                   "Engineer", "Design", "Artwork", "Photography By", "Written-By",
                                   "Composed By", "Arranged By", "Programmed By", "Mastered By",
                                   "Lacquer Cut By", "Liner Notes", "Management", "Crew", "A&R",
                                   "Remix", "DJ Mix", "Lyrics By", "Recorded By", "Art Direction"])
def test_ruoli_non_musicali(ruolo):
    assert not e_musicale(ruolo)


def test_elenco_complessivo_da_disco_e_tracce():
    elenco = musicisti_da_discogs(carica_fixture("discogs_crediti.json"))
    assert elenco == [
        Musicista("Mario Rossi", ["Basso", "Contrabbasso"]),
        Musicista("Banda Del Paese", ["Interpreti"]),
        Musicista("Sally Herbert", ["Direttore"]),
        Musicista("Giulia Verdi", ["Voce", "Cori"]),
        Musicista("Carlo Neri", ["Batteria"]),
        Musicista("Dego", ["Battimani"]),
        Musicista("Anna Flauto", ["Flauto dolce"]),
        Musicista("Ospite", ["Ospite"]),
    ]


def test_strumento_raro_resta_col_nome_discogs():
    j = {"extraartists": [{"name": "X", "role": "Hurdy Gurdy", "id": 1}], "tracklist": []}
    assert musicisti_da_discogs(j) == [Musicista("X", ["Hurdy Gurdy"])]


def test_senza_id_si_unisce_per_nome():
    j = {"extraartists": [{"name": "Y", "role": "Piano"}],
         "tracklist": [{"extraartists": [{"name": "Y", "role": "Organ"}]}]}
    assert musicisti_da_discogs(j) == [Musicista("Y", ["Pianoforte", "Organo"])]


def test_json_senza_crediti():
    assert musicisti_da_discogs({}) == []
    assert musicisti_da_discogs({"tracklist": [{"title": "a"}]}) == []


REALI = Path(__file__).parent / "fixture" / "reali"


@pytest.mark.skipif(not (REALI / "release_214704.json").exists(), reason="risposte reali non presenti")
def test_dati_reali_crediti_solo_nelle_tracce():
    # Silver Or Lead: sul disco solo crediti non musicali, i musicisti stanno nelle tracce.
    elenco = musicisti_da_discogs(json.loads((REALI / "release_214704.json").read_text(encoding="utf-8")))
    nomi = {m.nome: m.strumenti for m in elenco}
    assert "Eliot Levin" in nomi and "Sassofono" in nomi["Eliot Levin"]
    assert "Steve Belkowitz" not in nomi   # fotografo
    assert "Fluxism" not in nomi           # grafica
