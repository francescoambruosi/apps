-- Versione 2: persone di ogni disco, per cercare per artista o per musicista.
-- Una riga per persona: le parole cercate devono stare tutte nello stesso nome.
CREATE TABLE persona_release (
    release_id INTEGER NOT NULL REFERENCES release(id) ON DELETE CASCADE,
    tipo       TEXT NOT NULL CHECK (tipo IN ('artista', 'musicista')),
    nome       TEXT NOT NULL,
    nome_norm  TEXT NOT NULL,     -- minuscolo, senza accenti e simboli, con uno spazio davanti
    strumenti  TEXT NOT NULL DEFAULT ''
);
CREATE INDEX persona_release_r ON persona_release(release_id);
