from conftest import carica_fixture
from discoteca.db.repository import inserisci_copia, leggi_copia, salva_release
from discoteca.fonti.discogs import ErroreDiscogs
from discoteca.fonti.mappatura import release_da_discogs
from discoteca.modelli import CopiaDati, Identificativo, ReleaseDati
from discoteca.servizi.inserimento import (
    Candidato, cerca_candidati, compatibile, dettaglio_candidato, salva_nuovo_disco,
)

RISULTATO_DISCOGS = {
    "id": 26870, "type": "release", "title": "Vikter Duplaix - DJ-Kicks", "year": "2002",
    "country": "Germany", "format": ["CD", "Mixed"], "label": ["!K7 Records", "DJ-Kicks"],
    "catno": "!K7115 CD", "barcode": ["730003711527"], "cover_image": "https://i.discogs.com/c.jpg",
}


class DiscogsFinto:
    def __init__(self, risposte=None, errore=False):
        self.risposte = list(risposte or [])
        self.ricerche = []
        self.errore = errore

    def cerca(self, barcode=None, catno=None, testo=None):
        self.ricerche.append({"barcode": barcode, "catno": catno, "testo": testo})
        if self.errore:
            raise ErroreDiscogs(500, "giù")
        return self.risposte.pop(0) if self.risposte else []

    def release(self, rid):
        return carica_fixture("discogs_release_completa.json")


class MBFinto:
    def __init__(self, risultati=None):
        self.risultati = risultati or []
        self.ricerche = []

    def cerca_barcode(self, codice):
        self.ricerche.append(codice)
        return self.risultati

    def url_copertina(self, mbid):
        return f"https://coverartarchive.org/release/{mbid}/front-500"


def test_varianti_barcode_fino_al_primo_risultato(db):
    d = DiscogsFinto([[], [RISULTATO_DISCOGS]])
    esito = cerca_candidati(db, d, MBFinto(), codice="077774644024")
    assert [r["barcode"] for r in d.ricerche] == ["077774644024", "0077774644024"]
    c = esito.candidati[0]
    assert (c.fonte, c.id_fonte, c.artisti_testo, c.titolo, c.anno, c.paese) == \
        ("discogs", "26870", "Vikter Duplaix", "DJ-Kicks", 2002, "Germany")
    assert (c.formato, c.etichetta, c.catno) == ("CD, Mixed", "!K7 Records", "!K7115 CD")


def test_discogs_vuoto_usa_musicbrainz(db):
    mb = MBFinto(carica_fixture("mb_ricerca_barcode.json")["releases"])
    esito = cerca_candidati(db, DiscogsFinto(), mb, codice="730003711527")
    assert {c.fonte for c in esito.candidati} == {"musicbrainz"}
    assert esito.candidati[0].url_copertina.startswith("https://coverartarchive.org/release/")
    assert mb.ricerche == ["730003711527"]


def test_discogs_in_errore_avvisa_e_usa_musicbrainz(db):
    mb = MBFinto(carica_fixture("mb_ricerca_barcode.json")["releases"])
    esito = cerca_candidati(db, DiscogsFinto(errore=True), mb, codice="730003711527")
    assert esito.candidati and esito.avvisi and "500" in esito.avvisi[0]


def test_ricerca_per_catno_o_testo(db):
    d = DiscogsFinto([[RISULTATO_DISCOGS]])
    esito = cerca_candidati(db, d, MBFinto(), catno="!K7115 CD")
    assert d.ricerche == [{"barcode": None, "catno": "!K7115 CD", "testo": None}]
    assert len(esito.candidati) == 1


def test_copie_esistenti(db):
    r = ReleaseDati(titolo="Già mio", identificativi=[Identificativo("Barcode", "730003711527")])
    cid = inserisci_copia(db, salva_release(db, r), CopiaDati(aggiunto_il="x"), "sincronizzato")
    esito = cerca_candidati(db, DiscogsFinto([[RISULTATO_DISCOGS]]), MBFinto(), codice="7 30003 71152 7")
    assert esito.copie_esistenti == [cid]


def test_compatibile():
    r = release_da_discogs(carica_fixture("discogs_release_completa.json"))  # matrice DMM-1A, Italy
    assert compatibile(r, matrice="dmm 1a")
    assert compatibile(r, paese="italy")
    assert not compatibile(r, paese="Germany")
    assert not compatibile(r, matrice="XYZ")
    assert compatibile(r)


def test_dettaglio_candidati():
    disc = Candidato("discogs", "1234567", "Banana Republic", "", None, None, "", "", "", None)
    assert dettaglio_candidato(DiscogsFinto(), MBFinto(), disc).discogs_id == 1234567
    grezzo = carica_fixture("mb_ricerca_barcode.json")["releases"][0]
    mb = Candidato("musicbrainz", grezzo["id"], "", "", None, None, "", "", "", None, dati_fonte=grezzo)
    assert dettaglio_candidato(DiscogsFinto(), MBFinto(), mb).mbid == grezzo["id"]


def test_salva_con_discogs_accoda_aggiungi(db, tmp_path):
    r = release_da_discogs(carica_fixture("discogs_release_completa.json"))
    cid = salva_nuovo_disco(db, r, CopiaDati(stato_supporto="Mint (M)"), {"scaffale": "B3"},
                            b"img", tmp_path, riduttore=lambda d: d)
    c = leggi_copia(db, cid)
    assert (c["stato_discogs"], c["scaffale"], c["stato_supporto"]) == ("da_inviare", "B3", "Mint (M)")
    ops = db.execute("select tipo, copia_id from operazione_discogs").fetchall()
    assert [tuple(o) for o in ops] == [("aggiungi", cid)]
    assert (tmp_path / "copertine").exists()


def test_salva_senza_discogs(db, tmp_path):
    r = ReleaseDati(titolo="Nastro raro", fonte="manuale")
    cid = salva_nuovo_disco(db, r, CopiaDati(), {}, None, tmp_path)
    assert leggi_copia(db, cid)["stato_discogs"] == "non_su_discogs"
    assert db.execute("select count(*) from operazione_discogs").fetchone()[0] == 0


def test_copertina_illeggibile_non_perde_il_disco(db, tmp_path):
    def rotto(_):
        raise ValueError("immagine non leggibile")
    r = release_da_discogs(carica_fixture("discogs_release_completa.json"))
    cid = salva_nuovo_disco(db, r, CopiaDati(), {}, b"xx", tmp_path, riduttore=rotto)
    assert leggi_copia(db, cid)["stato_discogs"] == "da_inviare"
