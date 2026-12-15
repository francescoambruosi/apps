-- Schema del catalogo, versione 1. Vedi §7 del documento di progetto.

CREATE TABLE versione_schema (
    versione   INTEGER PRIMARY KEY,
    applicata_il TEXT NOT NULL
);

CREATE TABLE release (
    id                INTEGER PRIMARY KEY,
    discogs_id        INTEGER UNIQUE,
    discogs_master_id INTEGER,
    mbid              TEXT,
    titolo            TEXT NOT NULL,
    artisti_testo     TEXT NOT NULL DEFAULT '',
    anno              INTEGER,
    paese             TEXT,
    note              TEXT,
    fonte             TEXT NOT NULL CHECK (fonte IN ('discogs','musicbrainz','manuale')),
    json_fonte        TEXT,
    aggiornato_il     TEXT NOT NULL
);

CREATE TABLE artista (
    id               INTEGER PRIMARY KEY,
    discogs_id       INTEGER,
    nome             TEXT NOT NULL,
    nome_ordinamento TEXT NOT NULL
);
CREATE INDEX artista_discogs ON artista(discogs_id);
CREATE INDEX artista_nome ON artista(nome);

CREATE TABLE release_artista (
    release_id INTEGER NOT NULL REFERENCES release(id) ON DELETE CASCADE,
    artista_id INTEGER NOT NULL REFERENCES artista(id),
    ruolo      TEXT NOT NULL DEFAULT '',
    join_testo TEXT NOT NULL DEFAULT '',
    posizione  INTEGER NOT NULL
);
CREATE INDEX release_artista_r ON release_artista(release_id);

CREATE TABLE etichetta (
    id         INTEGER PRIMARY KEY,
    discogs_id INTEGER,
    nome       TEXT NOT NULL
);
CREATE INDEX etichetta_nome ON etichetta(nome);

CREATE TABLE release_etichetta (
    release_id   INTEGER NOT NULL REFERENCES release(id) ON DELETE CASCADE,
    etichetta_id INTEGER NOT NULL REFERENCES etichetta(id),
    catno        TEXT NOT NULL DEFAULT '',
    posizione    INTEGER NOT NULL
);
CREATE INDEX release_etichetta_r ON release_etichetta(release_id);

CREATE TABLE formato (
    release_id  INTEGER NOT NULL REFERENCES release(id) ON DELETE CASCADE,
    nome        TEXT NOT NULL,
    quantita    INTEGER NOT NULL DEFAULT 1,
    descrizioni TEXT NOT NULL DEFAULT '',   -- 'LP, Album, 33 ⅓ RPM' come Discogs
    testo       TEXT NOT NULL DEFAULT '',
    posizione   INTEGER NOT NULL
);
CREATE INDEX formato_r ON formato(release_id);
CREATE INDEX formato_nome ON formato(nome);

CREATE TABLE identificativo (
    release_id  INTEGER NOT NULL REFERENCES release(id) ON DELETE CASCADE,
    tipo        TEXT NOT NULL,
    valore      TEXT NOT NULL,
    valore_norm TEXT NOT NULL,
    descrizione TEXT NOT NULL DEFAULT ''
);
CREATE INDEX identificativo_r ON identificativo(release_id);
CREATE INDEX identificativo_cerca ON identificativo(tipo, valore_norm);

CREATE TABLE traccia (
    release_id INTEGER NOT NULL REFERENCES release(id) ON DELETE CASCADE,
    posizione  TEXT NOT NULL DEFAULT '',
    titolo     TEXT NOT NULL,
    durata     TEXT NOT NULL DEFAULT '',
    tipo       TEXT NOT NULL DEFAULT 'track',
    ordine     INTEGER NOT NULL
);
CREATE INDEX traccia_r ON traccia(release_id);

CREATE TABLE genere (
    release_id INTEGER NOT NULL REFERENCES release(id) ON DELETE CASCADE,
    nome       TEXT NOT NULL
);
CREATE INDEX genere_r ON genere(release_id);

CREATE TABLE stile (
    release_id INTEGER NOT NULL REFERENCES release(id) ON DELETE CASCADE,
    nome       TEXT NOT NULL
);
CREATE INDEX stile_r ON stile(release_id);

-- Solo l'immagine principale, ridotta a riquadro 500×550.
CREATE TABLE immagine (
    release_id      INTEGER NOT NULL REFERENCES release(id) ON DELETE CASCADE,
    tipo            TEXT NOT NULL,
    url             TEXT NOT NULL DEFAULT '',
    percorso_locale TEXT,
    larghezza       INTEGER,
    altezza         INTEGER,
    posizione       INTEGER NOT NULL
);
CREATE INDEX immagine_r ON immagine(release_id);

CREATE TABLE copia (
    id                  INTEGER PRIMARY KEY,
    release_id          INTEGER NOT NULL REFERENCES release(id),
    discogs_instance_id INTEGER UNIQUE,
    discogs_folder_id   INTEGER,
    stato_supporto      TEXT,
    stato_copertina     TEXT,
    note                TEXT,
    valutazione         INTEGER CHECK (valutazione IS NULL OR valutazione BETWEEN 0 AND 5),
    scaffale            TEXT,
    prezzo_pagato       REAL,
    valuta              TEXT,
    data_acquisto       TEXT,
    luogo_acquisto      TEXT,
    aggiunto_il         TEXT NOT NULL,
    stato_discogs       TEXT NOT NULL CHECK (stato_discogs IN
        ('sincronizzato','da_inviare','da_rimuovere','errore','non_su_discogs')),
    errore_discogs      TEXT,
    eliminato_il        TEXT
);
CREATE INDEX copia_release ON copia(release_id);
CREATE INDEX copia_stato ON copia(stato_discogs);

CREATE TABLE operazione_discogs (
    id            INTEGER PRIMARY KEY,
    copia_id      INTEGER NOT NULL REFERENCES copia(id),
    tipo          TEXT NOT NULL CHECK (tipo IN
        ('aggiungi','aggiorna_campi','rimuovi','cambia_edizione')),
    dati_json     TEXT NOT NULL DEFAULT '{}',
    fase          INTEGER NOT NULL DEFAULT 0,
    tentativi     INTEGER NOT NULL DEFAULT 0,
    ultimo_errore TEXT,
    creata_il     TEXT NOT NULL,
    completata_il TEXT
);
CREATE INDEX operazione_aperta ON operazione_discogs(completata_il, id);

CREATE VIRTUAL TABLE ricerca_fts USING fts5(
    release_id UNINDEXED,
    testo,
    tokenize = "unicode61 remove_diacritics 2"
);
