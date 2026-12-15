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


def test_cartella_predefinita_non_dipende_dal_nome_applicazione(monkeypatch, tmp_path):
    # Stessa cartella con o senza nome dell'applicazione impostato (--verifica non crea finestre).
    from PySide6.QtCore import QCoreApplication, QStandardPaths
    monkeypatch.delenv("DISCOTECA_DATI", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    QStandardPaths.setTestModeEnabled(False)
    vecchio = QCoreApplication.applicationName()
    try:
        QCoreApplication.setApplicationName("python")
        a = cartella_dati()
        QCoreApplication.setApplicationName("Discoteca")
        b = cartella_dati()
    finally:
        QCoreApplication.setApplicationName(vecchio)
    assert a == b
    assert a.name == "Discoteca" and a.parent.name != "Discoteca"
