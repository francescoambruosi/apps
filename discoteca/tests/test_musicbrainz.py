from conftest import Orologio, RispostaFinta, SessioneFinta, carica_fixture
from discoteca.fonti.mappatura import release_da_musicbrainz
from discoteca.fonti.musicbrainz import ClientMusicBrainz


class LimitatoreContatore:
    def __init__(self):
        self.chiamate = 0

    def attendi(self):
        self.chiamate += 1


def test_mappatura_reale_e_sintetica():
    j = carica_fixture("mb_ricerca_barcode.json")
    reale = release_da_musicbrainz(j["releases"][0])
    assert reale.fonte == "musicbrainz" and reale.mbid == "08de4d9d-daa4-471e-b222-8d1ea53cf6db"
    assert reale.titolo == "DJ-Kicks: Vikter Duplaix" and reale.artisti_testo == "Vikter Duplaix"
    assert reale.anno == 2002 and reale.paese == "DE"
    assert [(e.nome, e.catno) for e in reale.etichette] == [("!K7", "!K7115CD")]
    assert reale.formati[0].nome == "CD"
    assert ("Barcode", "730003711527") in [(i.tipo, i.valore) for i in reale.identificativi]
    s = release_da_musicbrainz(j["releases"][1])
    assert s.anno == 1983
    assert s.artisti_testo == "Vasco Rossi feat. Ospite"
    assert [f.nome for f in s.formati] == ["Vinyl", "Cassette"]


def test_release_senza_campi_opzionali():
    r = release_da_musicbrainz({"id": "x", "title": "T"})
    assert r.anno is None and r.formati == [] and r.etichette == [] and r.identificativi == []


def test_client_user_agent_e_limitatore():
    lim = LimitatoreContatore()
    s = SessioneFinta([RispostaFinta(200, {"releases": [{"id": "a"}]})])
    c = ClientMusicBrainz(sessione=s, limitatore=lim)
    assert c.cerca_barcode("123") == [{"id": "a"}]
    r = s.richieste[0]
    assert r["url"] == "https://musicbrainz.org/ws/2/release/"
    assert r["params"] == {"query": "barcode:123", "fmt": "json"}
    assert r["headers"]["User-Agent"] == "Discoteca/0.1 +locale"
    assert lim.chiamate == 1


def test_503_poi_200_e_tre_503_lista_vuota():
    o = Orologio()
    s = SessioneFinta([RispostaFinta(503, {"error": "busy"}), RispostaFinta(200, {"releases": [{"id": "b"}]})])
    c = ClientMusicBrainz(sessione=s, limitatore=LimitatoreContatore(), dormi=o.dormi)
    assert c.cerca_barcode("1") == [{"id": "b"}]
    s.risposte = [RispostaFinta(503, {"error": "busy"})] * 3
    assert c.cerca_barcode("1") == []
    assert c.ultimo_avviso and "503" in c.ultimo_avviso


def test_url_copertina():
    assert ClientMusicBrainz(sessione=SessioneFinta()).url_copertina("m1") == \
        "https://coverartarchive.org/release/m1/front-500"
