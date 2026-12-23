from discoteca.db.connessione import apri_database, VERSIONE_SCHEMA


def test_schema_crea_tabelle(db):
    nomi = {r["name"] for r in db.execute("select name from sqlite_master")}
    for t in ["release", "artista", "release_artista", "etichetta", "release_etichetta",
              "formato", "identificativo", "traccia", "genere", "stile", "immagine",
              "copia", "operazione_discogs", "ricerca_fts", "persona_release", "versione_schema"]:
        assert t in nomi


def test_versione_e_chiavi_esterne(db):
    assert db.execute("select max(versione) from versione_schema").fetchone()[0] == VERSIONE_SCHEMA == 2
    assert db.execute("pragma foreign_keys").fetchone()[0] == 1


def test_riapertura_non_riapplica_schema(tmp_path):
    p = tmp_path / "x.sqlite"
    apri_database(p).close()
    c = apri_database(p)
    assert c.execute("select count(*) from versione_schema").fetchone()[0] == 1
    assert c.execute("pragma journal_mode").fetchone()[0] == "wal"
    c.close()


def test_stato_discogs_vincolato(db):
    import sqlite3, pytest
    db.execute("insert into release(titolo, artisti_testo, fonte, aggiornato_il) values('t','a','manuale','x')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("insert into copia(release_id, aggiunto_il, stato_discogs) values(1,'x','boh')")
