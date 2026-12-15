import pytest

from conftest import Orologio, RispostaFinta, SessioneFinta
from discoteca.fonti.discogs import ClientDiscogs, ErroreDiscogs


class LimitatoreNullo:
    def __init__(self):
        self.chiamate = 0

    def attendi(self):
        self.chiamate += 1


def client(risposte, **kw):
    s = SessioneFinta(risposte)
    o = Orologio()
    c = ClientDiscogs("T", "utente", sessione=s, limitatore=LimitatoreNullo(), dormi=o.dormi, **kw)
    return c, s, o


def test_intestazioni_e_url():
    c, s, _ = client([RispostaFinta(200, {"id": 1})])
    assert c.release(1) == {"id": 1}
    r = s.richieste[0]
    assert r["metodo"] == "GET" and r["url"] == "https://api.discogs.com/releases/1"
    assert r["headers"]["Authorization"] == "Discogs token=T"
    assert r["headers"]["User-Agent"] == "Discoteca/0.1 +locale"
    assert r["timeout"] == 20


def test_429_poi_200():
    c, s, o = client([RispostaFinta(429, {}), RispostaFinta(200, {"id": 2})])
    assert c.release(2) == {"id": 2}
    assert o.dormite == [60]


def test_tre_429_sollevano():
    c, s, o = client([RispostaFinta(429, {})] * 3)
    with pytest.raises(ErroreDiscogs) as e:
        c.release(3)
    assert e.value.status == 429


def test_5xx_riprovato():
    c, s, o = client([RispostaFinta(502, {}), RispostaFinta(200, {"ok": True})])
    assert c.identita() == {"ok": True}
    assert s.richieste[0]["url"] == "https://api.discogs.com/oauth/identity"


def test_404_solleva_con_messaggio():
    c, *_ = client([RispostaFinta(404, {"message": "Release not found."})])
    with pytest.raises(ErroreDiscogs) as e:
        c.release(4)
    assert e.value.status == 404 and "not found" in e.value.messaggio


def test_rimanenti_zero_fa_attendere():
    c, s, o = client([RispostaFinta(200, {}, {"X-Discogs-Ratelimit-Remaining": "0"}),
                      RispostaFinta(200, {})])
    c.release(5)
    assert o.dormite == []
    c.release(6)
    assert o.dormite == [60]


def test_pagina_collezione_e_ricerca():
    c, s, _ = client([RispostaFinta(200, {"releases": []}), RispostaFinta(200, {"results": [{"id": 9}]})])
    c.pagina_collezione(2)
    r = s.richieste[0]
    assert r["url"] == "https://api.discogs.com/users/utente/collection/folders/0/releases"
    assert r["params"] == {"page": 2, "per_page": 100}
    assert c.cerca(barcode="123") == [{"id": 9}]
    assert s.richieste[1]["params"] == {"type": "release", "per_page": 50, "barcode": "123"}


def test_scrittura_collezione():
    c, s, _ = client([RispostaFinta(201, {"instance_id": 777, "resource_url": "x"}),
                      RispostaFinta(204), RispostaFinta(204), RispostaFinta(204)])
    assert c.aggiungi_a_collezione(10, 1) == 777
    assert s.richieste[0]["metodo"] == "POST"
    assert s.richieste[0]["url"].endswith("/users/utente/collection/folders/1/releases/10")
    c.imposta_campo(1, 10, 777, 3, "nota")
    assert s.richieste[1]["url"].endswith("/folders/1/releases/10/instances/777/fields/3")
    assert s.richieste[1]["json"] == {"value": "nota"}
    c.aggiorna_istanza(1, 10, 777, valutazione=4, nuova_cartella=5)
    assert s.richieste[2]["json"] == {"rating": 4, "folder_id": 5}
    c.rimuovi_istanza(1, 10, 777)
    assert s.richieste[3]["metodo"] == "DELETE"


def test_scarica_non_usa_limitatore():
    c, s, _ = client([RispostaFinta(200, None, contenuto=b"img")])
    assert c.scarica("https://i.discogs.com/a.jpg") == b"img"
    assert c.limitatore.chiamate == 0
    assert "Authorization" not in s.richieste[0]["headers"]
