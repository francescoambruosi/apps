from discoteca.config import Config, carica_config, cartella_dati, salva_config


def test_config_andata_e_ritorno(tmp_path, monkeypatch):
    monkeypatch.setenv("DISCOTECA_DATI", str(tmp_path))
    assert cartella_dati() == tmp_path
    assert carica_config() == Config()
    salva_config(Config(utente_discogs="frambro", token_discogs="t", cartella_nuovi=5))
    assert carica_config() == Config(utente_discogs="frambro", token_discogs="t", cartella_nuovi=5)


def test_config_ignora_chiavi_sconosciute(tmp_path, monkeypatch):
    monkeypatch.setenv("DISCOTECA_DATI", str(tmp_path))
    (tmp_path / "config.json").write_text('{"utente_discogs": "x", "vecchia": 1}', encoding="utf-8")
    assert carica_config().utente_discogs == "x"
