# Discoteca — Piano 1: fondamenta (dati, fonti, servizi) — Piano di implementazione

> **Per chi esegue:** SOTTO-SKILL RICHIESTO: superpowers:subagent-driven-development
> oppure superpowers:executing-plans, un task alla volta. I passi usano le caselle
> (`- [ ]`) per tenere traccia.

**Obiettivo:** costruire il nucleo senza interfaccia grafica. Comprende:
- database SQLite;
- mappatura dei dati Discogs e MusicBrainz;
- client delle API;
- import ripristinabile;
- ricerca dei candidati;
- coda di invio a Discogs;
- modifiche ed eliminazioni;
- export CSV e backup.

Tutto è coperto da test, così che il Piano 2 (interfaccia PySide6) debba solo
collegare i pezzi.

**Architettura:**
- **Pacchetto Python** `discoteca` in `src/`.
- **Database:** l'unico codice che scrive SQL è `db/repository.py`.
- **Fonti:**
  - i client di rete ricevono una sessione HTTP iniettata, così i test usano risposte
    registrate;
  - la mappatura JSON → dati è fatta di funzioni pure.
- **Servizi:**
  - sono sincroni e ricevono connessione e client come argomenti;
  - il Piano 2 li eseguirà in thread di lavoro Qt.
- **PySide6:** in questo piano si usa solo per ridurre le copertine (QImage, senza
  finestre).

**Tecnologie:**
- Python ≥ 3.12 (qui 3.13);
- SQLite con FTS5;
- requests;
- PySide6 6.12;
- pytest.

**Progetto:** `docs/specs/2026-12-15-catalogo-collezione-design.md`, da leggere
insieme a questo piano.

**Piano 2 (successivo, non qui):**
- finestra principale;
- finestra "Nuovo disco" con la modalità sessione;
- scheda;
- impostazioni;
- thread di lavoro;
- packaging per Windows e macOS.

Verrà scritto quando le interfacce di questo piano saranno stabili.

## Vincoli globali

- **Lingua:** italiano per nomi di dominio, commenti, docstring e messaggi di commit.
  Gli identificatori Python sono in italiano dove esprimono il dominio (`copia`,
  `release`, `scaffale`).
- **Dipendenze ammesse:**
  - di esecuzione: `requests`, `PySide6`;
  - di sviluppo: `pytest`.
  Nessun altro pacchetto senza approvazione dell'utente.
- **Nei test nessuna chiamata di rete reale:** sessioni finte e fixture JSON in
  `tests/fixture/`.
- **Valori Discogs memorizzati tali e quali:**
  - nomi dei formati;
  - descrizioni;
  - scala degli stati (`Mint (M)`, `Near Mint (NM or M-)`, `Very Good Plus (VG+)`,
    `Very Good (VG)`, `Good Plus (G+)`, `Good (G)`, `Fair (F)`, `Poor (P)`; per la
    copertina anche `Generic`, `No Cover`).
- **Copertine:** una sola versione JPEG, contenuta in un riquadro 500×550,
  proporzioni mantenute, nessun ingrandimento, qualità 85.
- **User-Agent** in ogni richiesta: `Discoteca/0.1 +locale`.
- **Discogs:**
  - autenticazione con l'intestazione `Authorization: Discogs token=<token>`;
  - non più di 60 richieste al minuto;
  - attesa sulle risposte 429.
- **MusicBrainz:** non più di 1 richiesta al secondo.
- **Prestazioni:** con 10.000 copie, `cerca_copie` deve rispondere in meno di 200 ms.
- **Fixture Discogs:** sono scritte a mano dalla forma documentata delle API
  [probabile]. Al primo collaudo reale vanno confrontate con risposte vere e, se
  diverse, sostituite.
- **Discogs richiede il token per ogni chiamata, compreso `GET /releases/{id}`.**
  [accertato: il 15/12/2026 una richiesta senza token ha risposto 401 "You must
  authenticate to access this resource."] Senza token l'app non può fare nulla su
  Discogs; le impostazioni devono chiederlo al primo avvio.
- **MusicBrainz risponde 503 quando è sovraccarico o si superano i limiti.**
  [accertato: 503 "The MusicBrainz web server is currently busy" il 15/12/2026]
  Il client lo tratta come Discogs tratta il 429: attesa e nuovo tentativo, poi
  rinuncia senza bloccare la ricerca su Discogs.

## Focus della revisione

1. **Codici a barre "sporchi".**
   - Spazi, trattini, codici UPC-A a 12 cifre contro EAN-13 con lo zero iniziale: la
     ricerca deve trovare lo stesso disco in tutte le forme. → Task 2, Task 9.
2. **Discogs risponde 429 a metà import.** Il programma attende e riprova; il disco non
   va segnato come fallito. → Task 5.
3. **Edizioni Discogs incomplete.**
   - Il programma non deve rompersi con:
     - `year` a 0 o assente;
     - nessuna immagine;
     - nessun identificativo;
     - tracklist con righe di tipo `heading`.
   - I nomi d'artista vanno puliti: `Mina (3)` → `Mina`. → Task 3.
4. **Ricerca con accenti e maiuscole.** `battiato` trova `Battiato` e `citta` trova
   `Città`. → Task 4.
5. **Cambio di edizione interrotto.**
   - Scenario: la rimozione su Discogs riesce, l'aggiunta fallisce.
   - Al nuovo tentativo non si rimuove una seconda volta: si fa solo l'aggiunta.
   → Task 10.

---

## Struttura dei file

```
discoteca/
  pyproject.toml
  src/discoteca/
    __init__.py
    config.py                 percorsi dati, lettura/scrittura configurazione
    modelli.py                dataclass condivise (ReleaseDati, CopiaDati, Candidato, ...)
    db/schema.sql             schema completo, versione 1
    db/connessione.py         apertura, PRAGMA, migrazioni
    db/repository.py          tutte le query
    fonti/codici.py           normalizzazione codici a barre
    fonti/limitatore.py       limitatore di frequenza
    fonti/discogs.py          client Discogs
    fonti/musicbrainz.py      client MusicBrainz e Cover Art Archive
    fonti/mappatura.py        JSON → modelli (funzioni pure)
    servizi/copertine.py      riduzione immagini
    servizi/import_discogs.py import iniziale e "controlla novità"
    servizi/inserimento.py    candidati, confronto, salvataggio nuovo disco
    servizi/coda_invio.py     elaborazione della coda verso Discogs
    servizi/copie.py          modifica, eliminazione, cestino, cambio edizione
    servizi/export_csv.py     CSV formato Discogs
    servizi/backup.py         backup automatico
  tests/
    conftest.py               fixture: db in memoria, sessione HTTP finta
    fixture/*.json            risposte API registrate
    test_*.py                 uno per modulo
```

---

### Task 1: Struttura del progetto e schema del database

**File:**
- Creare: `pyproject.toml`, `src/discoteca/__init__.py`, `src/discoteca/db/schema.sql`,
  `src/discoteca/db/connessione.py`, `tests/conftest.py`
- Test: `tests/test_connessione.py`

**Interfacce:**
- Produce:
  - `apri_database(percorso: str | Path) -> sqlite3.Connection`. Imposta
    `row_factory = sqlite3.Row`, `PRAGMA foreign_keys=ON` e `journal_mode=WAL` (tranne
    `:memory:`), poi applica lo schema se `versione_schema` è assente.
  - `VERSIONE_SCHEMA = 1`.
  - Fixture pytest `db` (connessione `:memory:` già migrata).

- [ ] **Passo 1:** `git init`. Creare `pyproject.toml`:
  - layout `src`;
  - dipendenze `requests` e `PySide6>=6.8`;
  - dipendenza di sviluppo opzionale `pytest`;
  - `[tool.pytest.ini_options] pythonpath=["src"]`.

  Creare l'ambiente virtuale `.venv` e installare in modalità modificabile:
  `pip install -e .[dev]`. Aggiungere un `.gitignore` con `.venv/`, `__pycache__/`,
  `*.sqlite`.
- [ ] **Passo 2:** scrivere il test che fallisce.

```python
def test_schema_crea_tabelle(db):
    nomi = {r["name"] for r in db.execute("select name from sqlite_master")}
    for t in ["release", "artista", "release_artista", "etichetta", "release_etichetta",
              "formato", "identificativo", "traccia", "genere", "stile", "immagine",
              "copia", "operazione_discogs", "ricerca_fts", "versione_schema"]:
        assert t in nomi

def test_versione_e_chiavi_esterne(db):
    assert db.execute("select max(versione) from versione_schema").fetchone()[0] == 1
    assert db.execute("pragma foreign_keys").fetchone()[0] == 1

def test_riapertura_non_riapplica_schema(tmp_path):
    p = tmp_path / "x.sqlite"
    apri_database(p).close()
    c = apri_database(p)
    assert c.execute("select count(*) from versione_schema").fetchone()[0] == 1
```

- [ ] **Passo 3:** eseguire `pytest tests/test_connessione.py -v`. Atteso: FAIL
  (modulo assente).
- [ ] **Passo 4:** scrivere `schema.sql` seguendo il §7 del progetto, colonne
  comprese, con questi vincoli:
  - `release.discogs_id UNIQUE`;
  - `copia.discogs_instance_id UNIQUE`;
  - `identificativo` ha la colonna in più `valore_norm` e un indice su
    `(tipo, valore_norm)`;
  - tabelle figlie con `ON DELETE CASCADE` su `release_id`;
  - `ricerca_fts` è `fts5(release_id UNINDEXED, testo, tokenize="unicode61 remove_diacritics 2")`;
  - `copia.stato_discogs` ha un `CHECK` sui cinque valori del §7;
  - `operazione_discogs.tipo` ha un `CHECK` su
    `'aggiungi','aggiorna_campi','rimuovi','cambia_edizione'`;
  - colonna in più `fase INTEGER DEFAULT 0` per il cambio di edizione (vedi Task 10).

  Poi implementare `apri_database`.
- [ ] **Passo 5:** eseguire `pytest -v`. Atteso: PASS.
- [ ] **Passo 6:** commit `"struttura progetto e schema database v1"`.

---

### Task 2: Normalizzazione dei codici a barre

**File:** creare `src/discoteca/fonti/codici.py`; test `tests/test_codici.py`.

**Interfacce:**
- Produce:
  - `normalizza_barcode(testo: str) -> str`: tiene solo le cifre.
  - `varianti_barcode(testo: str) -> list[str]`: forme equivalenti da cercare,
    normalizzata per prima, senza duplicati.
  - `ean_valido(cifre: str) -> bool`: verifica la cifra di controllo per lunghezze 8,
    12 e 13.

- [ ] **Passo 1:** scrivere il test che fallisce.

```python
def test_normalizza():
    assert normalizza_barcode(" 0 77774-6440 2 4\n") == "077774644024"

def test_varianti_upc_ean():
    assert varianti_barcode("077774644024") == ["077774644024", "0077774644024"]
    assert varianti_barcode("0077774644024") == ["0077774644024", "077774644024"]
    assert varianti_barcode("8012345678906") == ["8012345678906"]

def test_ean_valido():
    assert ean_valido("4006381333931") is True
    assert ean_valido("4006381333932") is False
    assert ean_valido("036000291452") is True   # UPC-A
    assert ean_valido("123") is False
```

- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare. Le varianti esistono solo tra 12 cifre (UPC-A) e 13
  cifre con lo `0` iniziale.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 3: Modelli e mappatura Discogs

**File:**
- Creare: `src/discoteca/modelli.py`, `src/discoteca/fonti/mappatura.py`
- Creare le fixture:
  - `tests/fixture/discogs_release_completa.json`: CD con 2 artisti (uno con
    suffisso ` (2)`), 2 etichette, formato `CD` con descrizioni
    `["Album", "Reissue"]`, identificativi `Barcode` e `Matrix / Runout`, tracklist
    con una riga `heading`, immagini primaria e secondaria;
  - `tests/fixture/discogs_release_minima.json`: `year: 0`, nessun `images`,
    `identifiers` o `styles`;
  - `tests/fixture/discogs_collezione_pagina1.json` e
    `tests/fixture/discogs_collezione_pagina2.json`: `pagination.pages = 2`, 3 voci,
    due con lo stesso `id` di release e `instance_id` diversi, `notes` con
    `field_id` 1, 2, 3;
  - `tests/fixture/discogs_campi.json`: campi `Media Condition` (id 1, dropdown),
    `Sleeve Condition` (id 2), `Notes` (id 3, textarea).
- Test: `tests/test_mappatura.py`

**Interfacce:**
- Produce in `modelli.py` (dataclass):
  - `ArtistaRif(nome: str, discogs_id: int | None, ruolo: str, join: str)`
  - `EtichettaRif(nome: str, discogs_id: int | None, catno: str)`
  - `Formato(nome: str, quantita: int, descrizioni: list[str], testo: str)`
  - `Identificativo(tipo: str, valore: str, descrizione: str)`
  - `Traccia(posizione: str, titolo: str, durata: str, tipo: str)`
  - `Immagine(tipo: str, url: str, larghezza: int, altezza: int)`
  - `ReleaseDati`, con i campi:
    - `titolo: str`
    - `artisti: list[ArtistaRif]`
    - `anno: int | None`
    - `paese: str | None`
    - `note: str | None`
    - `etichette: list[EtichettaRif]`
    - `formati: list[Formato]`
    - `identificativi: list[Identificativo]`
    - `tracce: list[Traccia]`
    - `generi: list[str]`
    - `stili: list[str]`
    - `immagini: list[Immagine]`
    - `fonte: str`
    - `json_fonte: str | None`
    - `discogs_id: int | None = None`
    - `discogs_master_id: int | None = None`
    - `mbid: str | None = None`

    Più la proprietà `artisti_testo -> str`, che unisce nome e `join` (ad esempio
    `"A & B"`).
  - `CopiaDati(release_discogs_id: int | None, discogs_instance_id: int | None, discogs_folder_id: int | None, stato_supporto: str | None, stato_copertina: str | None, note: str | None, valutazione: int | None, aggiunto_il: str)`
  - `CampiCollezione(supporto: int | None, copertina: int | None, note: int | None)`,
    con gli id dei campi personalizzati.
- Produce in `mappatura.py`:
  - `pulisci_nome_artista(nome: str) -> str`
  - `campi_da_json(json_campi: dict) -> CampiCollezione`, che trova i campi per nome:
    `"Media Condition"`, `"Sleeve Condition"`, `"Notes"`.
  - `release_da_discogs(j: dict) -> ReleaseDati`
  - `copia_da_voce_collezione(voce: dict, campi: CampiCollezione) -> CopiaDati`

- [ ] **Passo 1:** scrivere i test che falliscono.
  - `pulisci_nome_artista("Mina (3)") == "Mina"`.
  - `pulisci_nome_artista("Area (2) (Band)")`: si toglie solo il suffisso numerico
    finale, il resto resta invariato.
  - Su `release_completa`:
    - `discogs_id`, `artisti_testo` (es. `"Lucio Dalla & Francesco De Gregori"`);
    - 2 etichette con `catno`;
    - `formati[0].descrizioni == ["Album", "Reissue"]`;
    - `Barcode` presente;
    - la riga `heading` è mantenuta con `tipo == "heading"`;
    - `immagini[0].tipo == "primary"`;
    - `json.loads(json_fonte)["id"] == discogs_id`.
  - Su `release_minima`: `anno is None`, liste vuote, nessuna eccezione.
  - Sulla voce di collezione:
    - `stato_supporto` letto dal campo con id 1, `note` da id 3;
    - `valutazione` 0 → `None`;
    - `aggiunto_il` uguale a `date_added`.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
  - `fonte="discogs"`.
  - Il nome dell'artista usa `anv` se non vuoto, altrimenti `name`, in entrambi i
    casi pulito.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 4: Repository

**File:** creare `src/discoteca/db/repository.py`; test `tests/test_repository.py`.

**Interfacce:**
- Consuma: `apri_database` (Task 1), i modelli (Task 3), `varianti_barcode` (Task 2).
- Produce:
  - `salva_release(conn, r: ReleaseDati) -> int`
    - Se `discogs_id` è valorizzato fa un aggiornamento su quel campo, altrimenti un
      inserimento.
    - Sostituisce tutte le righe figlie, aggiorna `ricerca_fts` e restituisce
      `release.id`.
    - `valore_norm` vale `normalizza_barcode(valore)` per il tipo `Barcode`, il
      valore così com'è per gli altri.
  - `release_per_discogs_id(conn, discogs_id: int) -> int | None`
  - `carica_release(conn, release_id: int) -> ReleaseDati`
  - `inserisci_copia(conn, release_id: int, c: CopiaDati, stato_discogs: str, locali: dict | None = None) -> int`.
    `locali` può contenere `scaffale`, `prezzo_pagato`, `valuta`, `data_acquisto`,
    `luogo_acquisto`.
  - `copia_per_instance(conn, instance_id: int) -> int | None`
  - `aggiorna_copia(conn, copia_id: int, campi: dict) -> None`.
    Accetta solo colonne della tabella `copia`; un nome sconosciuto genera
    `ValueError`.
  - `leggi_copia(conn, copia_id: int) -> sqlite3.Row`
  - `copie_per_barcode(conn, codice: str) -> list[int]`. Cerca tutte le
    `varianti_barcode` ed esclude il cestino.
  - `cerca_copie(conn, testo: str = "", formati: list[str] | None = None, stato_discogs: str | None = None, includi_cestino: bool = False, limite: int | None = None) -> list[sqlite3.Row]`.
    Le righe hanno le colonne `copia_id`, `release_id`, `artisti_testo`, `titolo`,
    `anno`, `formato`, `scaffale`, `stato_discogs`, `percorso_copertina`. Ordine per
    artista e poi titolo.
  - `release_senza_dettaglio(conn) -> list[int]`. Restituisce i `discogs_id` con
    `json_fonte IS NULL`.
  - `imposta_percorso_immagine(conn, release_id: int, percorso: str) -> None`

- [ ] **Passo 1:** scrivere i test che falliscono.
  - Salvare due volte la stessa release (stesso `discogs_id`) dà lo stesso id, e le
    tracce non risultano duplicate.
  - Ricerca senza accenti:

```python
def test_ricerca_senza_accenti(db):
    rid = salva_release(db, release_con(titolo="La città", artisti=["Franco Battiato"]))
    inserisci_copia(db, rid, copia_vuota(), "sincronizzato")
    assert [r["titolo"] for r in cerca_copie(db, "battiato citta")] == ["La città"]
```

  - `copie_per_barcode("77774644024 ")` trova la copia salvata con `"0077774644024"`.
  - Il filtro `formati=["Cassette"]` esclude i CD.
  - Le copie con `eliminato_il` valorizzato non compaiono, salvo con
    `includi_cestino=True`.
  - Test di prestazioni, marcato `@pytest.mark.lento`:
    - generare 10.000 release e copie;
    - `cerca_copie(db, "ross")` impiega meno di 0,2 s, misurato con
      `time.perf_counter`;
    - `cerca_copie(db)` senza filtri impiega meno di 0,2 s.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
  - Il testo FTS contiene artisti, titolo, etichette, catno, tracce e note di copia e
    release.
  - Ogni parola della query diventa un prefisso: `battiato* citta*`.
  - Le virgolette nel testo dell'utente vanno neutralizzate.
  - Il formato mostrato è il `nome` del primo formato.
- [ ] **Passo 4:** eseguire `pytest -v`, compresi i test lenti. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 5: Limitatore e client Discogs

**File:**
- Creare: `src/discoteca/fonti/limitatore.py`, `src/discoteca/fonti/discogs.py`
- Modificare: `tests/conftest.py`, aggiungendo `SessioneFinta`, che registra le
  richieste e restituisce risposte in coda con status, json e intestazioni.
- Test: `tests/test_discogs.py`, `tests/test_limitatore.py`

**Interfacce:**
- Produce:
  - `Limitatore(al_minuto: int, intervallo_minimo: float = 0.0, orologio=time.monotonic, dormi=time.sleep)`,
    con il metodo `attendi() -> None`. È una finestra scorrevole di 60 s, più una
    distanza minima tra due chiamate consecutive.
  - `ErroreDiscogs(Exception)`, con gli attributi `status: int` e `messaggio: str`.
  - `ClientDiscogs(token: str, utente: str, sessione=None, limitatore=None, dormi=time.sleep)`,
    con i metodi:
    - `identita() -> dict`, da `GET /oauth/identity`
    - `pagina_collezione(pagina: int, per_pagina: int = 100) -> dict`, da
      `GET /users/{utente}/collection/folders/0/releases`
    - `campi_collezione() -> dict`, da `GET /users/{utente}/collection/fields`
    - `cartelle() -> dict`
    - `release(release_id: int) -> dict`, da `GET /releases/{id}`
    - `cerca(barcode: str | None = None, catno: str | None = None, testo: str | None = None) -> list[dict]`,
      da `GET /database/search` con `type=release` e `per_page=50`
    - `aggiungi_a_collezione(release_id: int, cartella_id: int) -> int`, da
      `POST .../folders/{c}/releases/{r}`; restituisce `instance_id`
    - `imposta_campo(cartella_id: int, release_id: int, instance_id: int, campo_id: int, valore: str) -> None`,
      da `POST .../instances/{i}/fields/{f}` con `{"value": valore}`
    - `aggiorna_istanza(cartella_id: int, release_id: int, instance_id: int, valutazione: int | None = None, nuova_cartella: int | None = None) -> None`
    - `rimuovi_istanza(cartella_id: int, release_id: int, instance_id: int) -> None`, da
      `DELETE`
    - `scarica(url: str) -> bytes`, per le immagini; usa lo stesso User-Agent ma non
      passa dal limitatore.
  - Base URL: `https://api.discogs.com`.

- [ ] **Passo 1:** scrivere i test che falliscono.
  - Limitatore con orologio finto: alla 61ª chiamata entro 60 s, `dormi` viene
    chiamato con il tempo residuo.
  - Con `intervallo_minimo=1.0`, due chiamate a 0,3 s di distanza fanno dormire
    0,7 s.
  - Il client invia `Authorization: Discogs token=T` e
    `User-Agent: Discoteca/0.1 +locale`.
  - Una risposta 429 seguita da 200: il client chiama `dormi(60)` e restituisce il
    risultato del 200. Tre 429 di fila sollevano `ErroreDiscogs(status=429)`.
  - Una risposta 404 solleva `ErroreDiscogs` con `status == 404`.
  - Con `X-Discogs-Ratelimit-Remaining: 0` il client dorme prima della richiesta
    successiva.
  - `aggiungi_a_collezione` restituisce `instance_id` dal corpo della risposta 201.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare con `requests.Session`. Timeout di 20 s, gestione
  dei 5xx come i 429 (fino a 3 tentativi).
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 6: Client e mappatura MusicBrainz

**File:**
- Creare: `src/discoteca/fonti/musicbrainz.py`
- Modificare: `src/discoteca/fonti/mappatura.py`
- Creare la fixture: `tests/fixture/mb_ricerca_barcode.json`, con 2 release,
  `artist-credit`, `label-info`, `media` (formato `CD`), `date: "1984-03"`, `country`.
- Test: `tests/test_musicbrainz.py`

**Interfacce:**
- Produce:
  - `ClientMusicBrainz(sessione=None, limitatore=None)`. Il limitatore predefinito è
    `Limitatore(60, intervallo_minimo=1.0)`. Metodi:
    - `cerca_barcode(codice: str) -> list[dict]`, da `GET https://musicbrainz.org/ws/2/release/?query=barcode:{codice}&fmt=json`
    - `url_copertina(mbid: str) -> str`, che restituisce `https://coverartarchive.org/release/{mbid}/front-500`
  - `release_da_musicbrainz(j: dict) -> ReleaseDati`, con queste regole:
    - `fonte="musicbrainz"`, `mbid=j["id"]`;
    - anno dalle prime 4 cifre di `date`;
    - formato da `media[*].format`, con la mappatura
      `{"CD": "CD", "Cassette": "Cassette", "12\" Vinyl": "Vinyl", "7\" Vinyl": "Vinyl", "Vinyl": "Vinyl"}`;
      i formati non previsti passano invariati.

- [ ] **Passo 1:** scrivere i test che falliscono.
  - Un 503 seguito da 200 restituisce il risultato; tre 503 di fila restituiscono una
    lista vuota (non un'eccezione) e registrano l'avviso.
  - Mappatura della fixture: `anno == 1984`, `formati[0].nome == "CD"`, `catno`
    presente, `mbid` presente.
  - Il client invia `User-Agent: Discoteca/0.1 +locale` e passa dal limitatore a
    ogni richiesta (limitatore finto che conta le chiamate).
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 7: Configurazione e copertine

**File:**
- Creare: `src/discoteca/config.py`, `src/discoteca/servizi/copertine.py`
- Test: `tests/test_config.py`, `tests/test_copertine.py`

**Interfacce:**
- Produce:
  - `cartella_dati() -> Path`: `QStandardPaths.AppDataLocation`, oppure la variabile
    d'ambiente `DISCOTECA_DATI` se impostata (per i test).
  - `@dataclass Config(utente_discogs: str = "", token_discogs: str = "", cartella_nuovi: int = 1)`
  - `carica_config() -> Config` e `salva_config(c: Config) -> None`, su `config.json`
    nella cartella dati.
  - `riduci_copertina(dati: bytes, max_l: int = 500, max_a: int = 550, qualita: int = 85) -> bytes`:
    JPEG via QImage; solleva `ValueError` se l'immagine non è leggibile.
  - `salva_copertina(conn, release_id: int, dati: bytes, cartella: Path) -> str`:
    scrive `copertine/<release_id>.jpg`, chiama `imposta_percorso_immagine` e
    restituisce il percorso relativo.

- [ ] **Passo 1:** scrivere i test che falliscono.

```python
@pytest.mark.parametrize("dim,atteso", [
    ((1200, 1200), (500, 500)),    # quadrata
    ((600, 1000),  (330, 550)),    # verticale, tipo cassetta
    ((1000, 500),  (500, 250)),    # larga
    ((300, 300),   (300, 300)),    # piccola: nessun ingrandimento
])
def test_riduci(dim, atteso):
    out = riduci_copertina(png_di(*dim))
    img = QImage.fromData(out)
    assert (img.width(), img.height()) == atteso
    assert out[:2] == b"\xff\xd8"   # JPEG
```

  Altri test:
  - byte non validi sollevano `ValueError`;
  - `salva_config` seguito da `carica_config` restituisce gli stessi valori, con
    `DISCOTECA_DATI` puntato a `tmp_path`.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
  - `QImage.scaled` con `KeepAspectRatio` e `SmoothTransformation`.
  - Nei test impostare `QT_QPA_PLATFORM=offscreen` in `conftest.py`.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 8: Import da Discogs (iniziale e "controlla novità")

**File:** creare `src/discoteca/servizi/import_discogs.py`; test
`tests/test_import_discogs.py`.

**Interfacce:**
- Consuma:
  - `ClientDiscogs` (Task 5)
  - mappatura (Task 3)
  - repository (Task 4)
  - `riduci_copertina` e `salva_copertina` (Task 7)
- Produce:
  - `@dataclass Avanzamento(fase: str, fatti: int, totale: int)`, dove `fase` vale
    `"elenco"` oppure `"dettagli"`.
  - `@dataclass EsitoImport(copie_nuove: int, dettagli_scaricati: int, errori: list[str], interrotto: bool)`
  - `importa_collezione(conn, client, cartella_dati: Path, avanzamento: Callable[[Avanzamento], None] = lambda a: None, fermati: Callable[[], bool] = lambda: False) -> EsitoImport`

    Comportamento:
    - **Fase elenco.** Scorre tutte le pagine. Per ogni voce:
      - se `instance_id` esiste già in locale la salta;
      - altrimenti salva una `ReleaseDati` provvisoria da `basic_information`, con
        `json_fonte=None`, e inserisce la copia con `stato_discogs='sincronizzato'`.
    - **Fase dettagli.** Per ogni `release_senza_dettaglio`:
      - scarica la release, la salva con `salva_release`;
      - scarica e salva la copertina primaria (o la prima disponibile); se fallisce
        aggiunge una voce agli errori e prosegue;
      - controlla `fermati()` tra un disco e l'altro.
    - La stessa funzione serve per "controlla novità": rieseguita, importa solo le
      istanze nuove.
  - Serve anche `release_provvisoria(basic_information: dict) -> ReleaseDati` in
    `mappatura.py`.

- [ ] **Passo 1:** scrivere i test che falliscono, con un client finto basato sulle
  fixture di collezione e di release.
  - Le 3 voci diventano 3 copie su 2 release; i due esemplari della stessa release
    non vengono fusi.
  - Se `fermati` restituisce `True` dopo il primo dettaglio:
    - `interrotto=True`;
    - una seconda esecuzione scarica solo il dettaglio mancante;
    - il numero totale di chiamate a `release()` è 2.
  - Una seconda esecuzione completa dà `copie_nuove == 0`.
  - Un'immagine che fallisce: errore registrato, release comunque salvata.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare. Un commit di transazione per ogni release, così
  un'interruzione non perde lavoro.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 9: Inserimento — candidati, confronto, salvataggio

**File:** creare `src/discoteca/servizi/inserimento.py`; test `tests/test_inserimento.py`.

**Interfacce:**
- Consuma: client Discogs e MusicBrainz, `varianti_barcode`, mappatura, repository,
  `accoda` (Task 10, stesso modulo coda: definire `accoda` qui per primo se il Task 10
  non è ancora fatto, poi spostarlo).
- Produce:
  - `@dataclass Candidato(fonte: str, id_fonte: str, titolo: str, artisti_testo: str, anno: int | None, paese: str | None, formato: str, etichetta: str, catno: str, url_copertina: str | None)`.
    Per Discogs `id_fonte` è `str(release_id)`, per MusicBrainz l'`mbid`.
  - `@dataclass EsitoRicerca(candidati: list[Candidato], copie_esistenti: list[int])`
  - `cerca_candidati(conn, discogs: ClientDiscogs, mb: ClientMusicBrainz, codice: str | None = None, catno: str | None = None, testo: str | None = None) -> EsitoRicerca`

    Ordine delle prove:
    1. Discogs per ogni variante del codice a barre, fermandosi alla prima con
       risultati;
    2. Discogs per catno o testo;
    3. MusicBrainz per codice a barre.

    `copie_esistenti` viene da `copie_per_barcode`.
  - `dettaglio_candidato(discogs, mb, c: Candidato) -> ReleaseDati`
  - `compatibile(r: ReleaseDati, matrice: str = "", paese: str = "") -> bool`

    Regole:
    - i campi vuoti si ignorano;
    - la matrice è compatibile se, dopo aver tolto spazi e trattini e convertito in
      maiuscolo, è contenuta in uno degli identificativi `Matrix / Runout`;
    - il paese si confronta senza distinguere maiuscole e minuscole.
  - `salva_nuovo_disco(conn, r: ReleaseDati, copia: CopiaDati, locali: dict, copertina: bytes | None, cartella_dati: Path) -> int`

    In un'unica transazione salva release, copia e copertina, poi accoda:
    - con `discogs_id` valorizzato: stato `da_inviare` e operazione `aggiungi`;
    - altrimenti: stato `non_su_discogs`, nessuna operazione.

    Restituisce `copia_id`.

- [ ] **Passo 1:** scrivere i test che falliscono.
  - Il codice `"77774644024"` senza zero: Discogs risponde vuoto per la prima variante
    e con 1 risultato per la seconda. Si ottiene 1 candidato e 2 chiamate a `cerca`.
  - Discogs vuoto: si usa MusicBrainz e i candidati hanno `fonte == "musicbrainz"`.
  - Il codice di una copia già posseduta finisce in `copie_esistenti`.
  - `compatibile(r, matrice="dmm 1a")` è vero se `r` ha `"DMM-1A"`; con `paese="Italy"`
    e `r.paese == "Germany"` è falso.
  - Salvataggio con `discogs_id`: la copia è `da_inviare` e c'è un'operazione
    `aggiungi`. Senza `discogs_id`: `non_su_discogs` e nessuna operazione.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 10: Coda di invio a Discogs

**File:** creare `src/discoteca/servizi/coda_invio.py`; test `tests/test_coda_invio.py`.

**Interfacce:**
- Produce:
  - `accoda(conn, copia_id: int, tipo: str, dati: dict | None = None) -> int`.
    Se esiste già un'operazione `aggiorna_campi` non completata per la stessa copia,
    la riusa invece di duplicarla.
  - `@dataclass EsitoCoda(riuscite: int, fallite: int)`
  - `elabora_coda(conn, client: ClientDiscogs, campi: CampiCollezione, cartella_predefinita: int) -> EsitoCoda`.
    Elabora le operazioni non completate in ordine di `id`. Per tipo:
    - **`aggiungi`:**
      1. `aggiungi_a_collezione`;
      2. salva `discogs_instance_id` e `discogs_folder_id`;
      3. imposta i campi stato supporto, stato copertina e note se valorizzati,
         poi la valutazione se valorizzata.
    - **`aggiorna_campi`:** reimposta i tre campi e la valutazione/cartella
      dall'attuale contenuto della copia.
    - **`rimuovi`:** `rimuovi_istanza`; azzera `discogs_instance_id`.
    - **`cambia_edizione`:** i dati portano il vecchio `release_discogs_id`. La colonna
      `fase` dice dove riprendere:
      - fase 0: rimuove la vecchia istanza e passa a fase 1 (salvata subito);
      - fase 1: aggiunge la nuova edizione come in `aggiungi`.
    - **In caso di successo:** `completata_il` valorizzato; la copia diventa
      `sincronizzato`, salvo dopo `rimuovi`, dove resta com'è.
    - **In caso di `ErroreDiscogs`:**
      - `tentativi += 1` e `ultimo_errore` valorizzato;
      - la copia diventa `errore` con `errore_discogs`;
      - si prosegue con le operazioni successive.
  - `conta_da_inviare(conn) -> int`

- [ ] **Passo 1:** scrivere i test che falliscono, con un client finto che registra le
  chiamate.
  - `aggiungi`: copia `sincronizzato`, `instance_id` salvato, `imposta_campo`
    chiamato con l'id del campo `Media Condition` e il valore `Near Mint (NM or M-)`.
  - Errore 500 su `aggiungi`: copia `errore`, `tentativi == 1`. Al giro successivo
    con il client funzionante: `sincronizzato`.
  - Cambio di edizione con aggiunta fallita (Focus della revisione 5):
    - al primo giro `rimuovi_istanza` è chiamato una volta e l'operazione resta in
      fase 1;
    - al secondo giro `rimuovi_istanza` non viene richiamato e `aggiungi_a_collezione`
      sì.
  - Due modifiche di seguito alla stessa copia producono una sola operazione
    `aggiorna_campi`.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 11: Modifiche, eliminazione, cestino, cambio di edizione

**File:** creare `src/discoteca/servizi/copie.py`; test `tests/test_copie.py`.

**Interfacce:**
- Consuma: repository, `accoda`.
- Produce:
  - `CAMPI_CONDIVISI = {"stato_supporto", "stato_copertina", "note", "valutazione", "discogs_folder_id"}`
  - `modifica_copia(conn, copia_id: int, campi: dict) -> None`.
    Salva i campi. Se almeno un campo condiviso è cambiato e la copia ha
    `discogs_instance_id`, accoda `aggiorna_campi` e imposta `da_inviare`.
  - `elimina_copia(conn, copia_id: int, anche_discogs: bool) -> None`.
    Imposta `eliminato_il`. Se `anche_discogs` è vero e c'è `discogs_instance_id`,
    accoda `rimuovi` con stato `da_rimuovere`.
  - `ripristina_copia(conn, copia_id: int) -> None`: azzera `eliminato_il`. Non
    riaggiunge a Discogs in automatico; il Piano 2 lo proporrà all'utente.
  - `cambia_edizione(conn, copia_id: int, nuova: ReleaseDati) -> None`.
    Salva la nuova release, ricollega la copia e, se aveva un'istanza Discogs, accoda
    `cambia_edizione` con il vecchio `release_discogs_id` e il vecchio `folder_id`.

- [ ] **Passo 1:** scrivere i test che falliscono.
  - Modificare solo lo `scaffale` non accoda nulla.
  - Modificare `stato_supporto` accoda `aggiorna_campi`.
  - `elimina_copia(..., anche_discogs=False)` non accoda nulla e la copia esce da
    `cerca_copie`.
  - Con `True` accoda `rimuovi`.
  - `ripristina_copia` riporta la copia in `cerca_copie`.
  - `cambia_edizione` accoda con i dati corretti.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 12: Export CSV e backup

**File:**
- Creare: `src/discoteca/servizi/export_csv.py`, `src/discoteca/servizi/backup.py`
- Test: `tests/test_export_csv.py`, `tests/test_backup.py`

**Interfacce:**
- Produce:
  - `COLONNE_DISCOGS = ["Catalog#", "Artist", "Title", "Label", "Format", "Rating", "Released", "release_id", "CollectionFolder", "Date Added", "Collection Media Condition", "Collection Sleeve Condition", "Collection Notes"]`
  - `esporta_csv(conn, percorso: Path, solo_non_sincronizzate: bool = True) -> int`.
    Restituisce il numero di righe ed esclude le copie senza `discogs_id` e quelle
    nel cestino.
  - `backup_se_necessario(percorso_db: Path, cartella: Path, ore: int = 24, conserva: int = 10, adesso: datetime | None = None) -> Path | None`.
    Usa `sqlite3.Connection.backup`; il nome file è
    `discoteca-AAAAMMGG-HHMMSS.sqlite`; elimina i backup più vecchi oltre `conserva`.

- [ ] **Passo 1:** scrivere i test che falliscono.
  - L'intestazione CSV è uguale a `COLONNE_DISCOGS`.
  - Una copia `non_su_discogs` è esclusa e `release_id` è corretto.
  - Il file è UTF-8 e gli accenti restano intatti.
  - Backup:
    - il primo crea il file;
    - un secondo dopo 1 ora restituisce `None`;
    - dopo 25 ore ne crea un altro;
    - con 12 backup ne restano 10;
    - il backup si riapre con `apri_database` e contiene le stesse copie.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
- [ ] **Passo 4:** eseguire l'intera suite con `pytest -v`. Atteso: tutto PASS.
- [ ] **Passo 5:** commit.

---

## Collaudo a carico dell'utente, alla fine del Piano 1

Il Piano 1 non ha interfaccia: il collaudo reale si fa con uno script.
- **Script:** `scripts/prova_discogs.py`, parte del Task 12, senza test. Dopo aver
  chiesto il token:
  - verifica l'identità;
  - scarica la prima pagina della collezione e 3 release;
  - salva le risposte in `tests/fixture/reali/` per confrontarle con le fixture
    scritte a mano.
- **Perché non si fa qui:** è l'unico modo di verificare la forma reale delle
  risposte. `api.discogs.com` è raggiungibile da questo ambiente, ma ogni chiamata
  richiede il token personale dell'utente.
  - In alternativa l'utente può salvare il token come segreto dell'ambiente cloud,
    così le fixture reali si registrano qui.
- **Cosa ne segue:** se le forme differiscono, si aggiornano fixture e mappatura
  prima del Piano 2.
