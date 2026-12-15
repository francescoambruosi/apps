from aiuti import attendi
from discoteca.config import Config
from discoteca.fonti.discogs import ClientDiscogs, ErroreDiscogs
from discoteca.ui.impostazioni import DialogoImpostazioni, client_da_config

CARTELLE = {"folders": [{"id": 0, "name": "All", "count": 6119},
                        {"id": 1, "name": "Uncategorized", "count": 6000},
                        {"id": 5, "name": "Cassette", "count": 119}]}


class Fabbrica:
    def __init__(self, errore=None):
        self.errore = errore
        self.creati = []

    def __call__(self, token, utente):
        self.creati.append((token, utente))
        fabbrica = self

        class Client:
            def identita(self):
                if fabbrica.errore:
                    raise fabbrica.errore
                return {"id": 3588232, "username": "frambro"}

            def cartelle(self):
                return CARTELLE

        return Client()


def verifica(d, token="T"):
    d.token.setText(token)
    d.pulsante_verifica.click()
    assert attendi(lambda: not d.in_verifica())


def test_verifica_riuscita(qapp):
    d = DialogoImpostazioni(Config(), fabbrica_client=Fabbrica())
    assert not d.pulsante_salva.isEnabled() or d.token.text() == ""
    verifica(d)
    assert d.utente.text() == "frambro"
    assert "Collegato come frambro" in d.esito.text()
    voci = [d.cartella.itemText(i) for i in range(d.cartella.count())]
    assert voci == ["Uncategorized", "Cassette"]
    assert d.cartella.currentData() == 1
    assert d.pulsante_salva.isEnabled()
    assert d.config_risultante() == Config("frambro", "T", 1)
    d.cartella.setCurrentIndex(1)
    assert d.config_risultante().cartella_nuovi == 5


def test_verifica_fallita(qapp):
    d = DialogoImpostazioni(Config(), fabbrica_client=Fabbrica(ErroreDiscogs(401, "You must authenticate")))
    verifica(d, "SBAGLIATO")
    assert "401" in d.esito.text() or "non valido" in d.esito.text()
    assert not d.pulsante_salva.isEnabled()


def test_token_cambiato_dopo_verifica_richiede_nuova_verifica(qapp):
    d = DialogoImpostazioni(Config(), fabbrica_client=Fabbrica())
    verifica(d)
    d.token.setText("ALTRO")
    assert not d.pulsante_salva.isEnabled()


def test_token_vuoto(qapp):
    d = DialogoImpostazioni(Config(), fabbrica_client=Fabbrica())
    assert d.token.text() == ""
    assert d.pulsante_salva.isEnabled()
    c = d.config_risultante()
    assert c.token_discogs == "" and client_da_config(c) is None


def test_config_esistente_salvabile_senza_riverifica(qapp):
    d = DialogoImpostazioni(Config("frambro", "T", 5), fabbrica_client=Fabbrica())
    assert d.pulsante_salva.isEnabled()
    assert d.utente.text() == "frambro"
    assert d.config_risultante() == Config("frambro", "T", 5)


def test_token_nascosto_e_mostra(qapp):
    from PySide6.QtWidgets import QLineEdit
    d = DialogoImpostazioni(Config(), fabbrica_client=Fabbrica())
    assert d.token.echoMode() == QLineEdit.EchoMode.Password
    d.pulsante_mostra.click()
    assert d.token.echoMode() == QLineEdit.EchoMode.Normal


def test_client_da_config():
    assert client_da_config(Config("frambro", "")) is None
    assert client_da_config(Config("", "T")) is None
    c = client_da_config(Config("frambro", "T"))
    assert isinstance(c, ClientDiscogs) and (c.utente, c.token) == ("frambro", "T")
