# Discoteca — Piano 2: interfaccia PySide6 — Piano di implementazione

> **Per chi esegue:** SOTTO-SKILL RICHIESTO: superpowers:subagent-driven-development
> oppure superpowers:executing-plans, un task alla volta. I passi usano le caselle
> (`- [ ]`) per tenere traccia.

**Obiettivo:** l'applicazione desktop completa sopra il nucleo del Piano 1. Comprende:
- finestra principale con filtri, elenco e scheda;
- finestra "Nuovo disco" con lettore e modalità sessione;
- modifica, cestino e cambio di edizione;
- impostazioni e import con avanzamento;
- coda di invio visibile;
- avvio con un clic su Windows e macOS.

**Architettura:**
- I widget non chiamano mai la rete né scrivono SQL: usano i servizi del Piano 1.
- Il lavoro lento (rete, import, coda) gira in un `QThreadPool` tramite
  `ui/lavoratore.py`. Ogni lavoro apre la **propria** connessione SQLite da
  `Archivio`: le connessioni non si condividono tra thread.
- I risultati tornano all'interfaccia con segnali Qt.

**Tecnologie:**
- PySide6 6.12: QtWidgets, QtTest per i test;
- SQLite;
- pytest, con Qt in modalità `offscreen`;
- nessun pacchetto nuovo.

**Progetto:** `docs/specs/2026-12-15-catalogo-collezione-design.md`, §8 e §8.4 in
particolare. Si costruisce sul Piano 1, `docs/plans/2026-12-15-piano-1-fondamenta.md`.

## Vincoli globali

- **Lingua:** italiano per testi dell'interfaccia, commenti e commit.
- **Dipendenze:** solo `PySide6`, `requests` e `pytest`.
  - Niente `pytest-qt`: i test usano `QApplication`, `QTest` e `QSignalSpy` di
    PySide6.
  - PyInstaller è fuori da questo piano (§Task 12).
- **Valori Discogs memorizzati tali e quali:**
  - stati: `Mint (M)`, `Near Mint (NM or M-)`, `Very Good Plus (VG+)`,
    `Very Good (VG)`, `Good Plus (G+)`, `Good (G)`, `Fair (F)`, `Poor (P)`;
  - solo per la copertina, in più: `Generic`, `No Cover`;
  - i menu a tendina mostrano questi stessi testi.
- **Etichette italiane dei formati** in interfaccia: `Vinyl` → "Vinile",
  `CD` → "CD", `Cassette` → "Cassetta"; gli altri formati restano invariati.
  Nel database restano i valori Discogs.
- **Stati Discogs mostrati:**
  - `sincronizzato` → "Su Discogs"
  - `da_inviare` → "Da inviare"
  - `da_rimuovere` → "Da rimuovere"
  - `errore` → "Errore invio"
  - `non_su_discogs` → "Non su Discogs"
- **La scelta dell'edizione è sempre dell'utente.**
  - Con un solo candidato serve comunque una conferma, che basta dare con Invio.
- **Prestazioni:**
  - il modello dell'elenco si ricarica con 10.000 copie in meno di 300 ms;
  - il filtro testuale parte 150 ms dopo l'ultimo tasto premuto.
- **Copertine:**
  - scheda: immagine locale ridotta (riquadro 500×550);
  - elenco: miniatura 48×48 ricavata al volo, in `QPixmapCache`.
- **Link Discogs:** `https://www.discogs.com/release/<discogs_id>`.
- **Configurazione:** il token è salvato in `config.json` nella cartella dati
  (progetto §11).
- **Test:** girano in `QT_QPA_PLATFORM=offscreen`. L'aspetto reale delle finestre e
  il lettore ottico si collaudano a mano su Windows e macOS (§Collaudo).

## Focus della revisione

1. **Lettore ottico molto veloce.**
   - Il lettore "digita" 13 cifre e Invio in pochi millisecondi, anche mentre i
     candidati precedenti si stanno ancora caricando.
   - La ricerca vale per l'ultimo codice, e i risultati di una ricerca superata
     vengono ignorati. → Task 7.
2. **Chiusura della finestra durante un lavoro in background.**
   - Esempi: chiudere durante l'import o durante l'invio della coda.
   - Niente crash; l'import si ferma in modo ordinato e riprende al prossimo
     avvio. → Task 2, Task 10.
3. **Primo avvio senza token.**
   - L'app si apre, mostra le impostazioni e non tenta chiamate Discogs.
   - "Nuovo disco" funziona comunque con MusicBrainz e con l'inserimento manuale.
     → Task 9, Task 11.
4. **Codice già posseduto.**
   - La scansione mostra l'avviso "Hai già questo disco" con le copie esistenti.
   - Si può comunque aggiungere una seconda copia. → Task 7.
5. **Copertina mancante o file cancellato a mano dalla cartella copertine.**
   - Elenco e scheda mostrano un segnaposto, senza errori. → Task 4, Task 5.

---

## Struttura dei file

```
src/discoteca/
  __main__.py               python -m discoteca → app.main()
  app.py                    avvio: QApplication, cartella dati, backup, finestra
  archivio.py               Archivio: percorso db + connessione per thread
  ui/__init__.py
  ui/testi.py               etichette italiane (formati, stati, scala condizioni)
  ui/lavoratore.py          esecuzione in background con segnali
  ui/modello_elenco.py      QAbstractTableModel delle copie
  ui/pannello_filtri.py     ricerca + filtri
  ui/scheda.py              scheda in sola lettura
  ui/modulo_copia.py        campi della copia (riusato in nuovo disco e modifica)
  ui/dialogo_elimina.py     scelta "solo locale" / "anche Discogs"
  ui/nuovo_disco.py         finestra Nuovo disco (ricerca, candidati, conferma, sessione)
  ui/manuale.py             inserimento manuale (disco non trovato)
  ui/impostazioni.py        utente, token, cartella predefinita
  ui/dialogo_import.py      import/novità con avanzamento e pausa
  ui/finestra_principale.py assemblaggio, menu, barra di stato, cestino
scripts/avvia_windows.bat, scripts/avvia_macos.command
tests/ui/conftest.py        fixture qapp, archivio su file temporaneo, client finti
tests/ui/test_*.py
```

---

### Task 1: Archivio, avvio e correzioni rimandate dal Piano 1

**File:**
- Creare: `src/discoteca/archivio.py`, `src/discoteca/app.py`,
  `src/discoteca/__main__.py`, `src/discoteca/ui/__init__.py`,
  `src/discoteca/ui/testi.py`, `tests/ui/conftest.py`
- Modificare: `src/discoteca/db/repository.py`, nelle funzioni `_query_fts` e
  `cerca_copie`
- Test: `tests/test_archivio.py`, `tests/test_repository.py` (aggiunte),
  `tests/ui/test_testi.py`

**Interfacce:**
- Produce:
  - `class Archivio(percorso_db: Path, cartella_dati: Path)`, con:
    - `connessione() -> sqlite3.Connection`: una per thread, in
      `threading.local`, aperta con `apri_database`;
    - `chiudi_tutte() -> None`.
  - `avvia_archivio(cartella: Path | None = None) -> Archivio`. Usa `cartella_dati()`
    se `cartella` è `None`, chiama `backup_se_necessario(db, cartella/"backup")`, poi
    apre il database `cartella/"discoteca.sqlite"`.
  - `app.main(argv: list[str] | None = None) -> int`: crea `QApplication`, chiama
    `avvia_archivio`, mostra `FinestraPrincipale` (Task 11) ed esegue
    `exec()`.
  - In `testi.py`:
    - `etichetta_formato(nome: str) -> str`
    - `etichetta_stato(stato: str) -> str`
    - `SCALA_SUPPORTO: list[str]` (8 valori), `SCALA_COPERTINA: list[str]`
      (10 valori: `Generic`, `No Cover` e gli 8 del supporto)
    - `FORMATI_FILTRO = ["Vinyl", "CD", "Cassette"]`
  - Nel repository:
    - `cerca_copie(..., cartella_discogs: int | None = None)`, nuovo parametro;
    - `cartelle_usate(conn) -> list[int]`, con le cartelle presenti fra le copie
      non nel cestino, ordinate;
    - le righe di `cerca_copie` hanno in più la colonna `errore_discogs`.
  - Fixture in `tests/ui/conftest.py`:
    - `qapp`, di sessione: `QApplication.instance() or QApplication([])`;
    - `archivio(tmp_path)`.

- [ ] **Passo 1:** scrivere i test che falliscono.
  - Thread diversi ricevono connessioni diverse; lo stesso thread riceve sempre la
    stessa:

```python
def test_connessione_per_thread(tmp_path):
    a = Archivio(tmp_path / "d.sqlite", tmp_path)
    c1 = a.connessione(); assert a.connessione() is c1
    altra = []
    t = threading.Thread(target=lambda: altra.append(a.connessione())); t.start(); t.join()
    assert altra[0] is not c1
```

  - `avvia_archivio(tmp_path)`:
    - crea `discoteca.sqlite`;
    - una seconda chiamata con database già esistente crea un file in
      `backup/`.
  - Una ricerca fatta solo di punteggiatura restituisce tutte le copie:
    `cerca_copie(db, "*")` restituisce le stesse righe di `cerca_copie(db)`;
    lo stesso vale per `"-"` e `"("`.
  - `cerca_copie(db, cartella_discogs=5)` restituisce solo le copie con
    `discogs_folder_id=5`.
  - `cartelle_usate` restituisce `[1, 5]`.
  - `etichetta_formato("Cassette") == "Cassetta"`, `etichetta_formato("Box Set") == "Box Set"`,
    `etichetta_stato("errore") == "Errore invio"`, `len(SCALA_COPERTINA) == 10`.
- [ ] **Passo 2:** eseguire `pytest -q`. Atteso: FAIL sui nuovi test.
- [ ] **Passo 3:** implementare. In `_query_fts` si scartano le parole senza
  caratteri alfanumerici (`any(ch.isalnum() for ch in parola)`).
- [ ] **Passo 4:** eseguire `pytest -q`. Atteso: PASS.
- [ ] **Passo 5:** commit `"archivio per thread, avvio e correzioni ricerca"`.

---

### Task 2: Lavoratore in background

**File:** creare `src/discoteca/ui/lavoratore.py`; test `tests/ui/test_lavoratore.py`.

**Interfacce:**
- Produce:
  - `class Lavoro(QObject)`, con i segnali:
    - `finito = Signal(object)`
    - `fallito = Signal(str)`
    - `avanzamento = Signal(object)`
  - `esegui(funzione: Callable[..., T], *args, **kw) -> Lavoro`.
    - Esegue in `QThreadPool.globalInstance()`.
    - Se la funzione accetta il parametro con nome `avanzamento`, le passa una
      callable che emette il segnale `avanzamento`.
    - Le eccezioni diventano `fallito(str(e))`.
    - I segnali arrivano nel thread dell'interfaccia.
  - `attendi_tutti(ms: int = 5000) -> bool`: `QThreadPool.globalInstance().waitForDone(ms)`.
    Si usa alla chiusura della finestra.
- Il `Lavoro` resta vivo finché non emette: tenerlo in un insieme a livello di
  modulo e toglierlo all'emissione.

- [ ] **Passo 1:** scrivere i test che falliscono.
  - `esegui(lambda: 41 + 1)` emette `finito(42)`, ricevuto entro 2 s con un
    `QEventLoop` e un timeout.
  - Una funzione che solleva `ValueError("no")` emette `fallito("no")`.
  - Una funzione con parametro `avanzamento` che lo chiama 3 volte produce 3
    emissioni di `avanzamento`.
  - La funzione gira in un thread diverso da quello del test: confrontare
    `threading.get_ident()`.
  - Lo slot collegato a `finito` gira nel thread principale.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare con `QRunnable` e un oggetto segnali `QObject`
  creato nel thread principale.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 3: Modello dell'elenco

**File:** creare `src/discoteca/ui/modello_elenco.py`; test
`tests/ui/test_modello_elenco.py`.

**Interfacce:**
- Consuma: `cerca_copie` (con `cartella_discogs`), `testi`.
- Produce: `class ModelloElenco(QAbstractTableModel)`, con:
  - `COLONNE = ["", "Artista", "Titolo", "Anno", "Formato", "Scaffale", "Discogs"]`,
    dove la colonna 0 è la copertina;
  - `__init__(cartella_dati: Path)`;
  - `imposta_righe(righe: list[sqlite3.Row]) -> None`, con
    `beginResetModel`/`endResetModel`;
  - `copia_id(riga: int) -> int`;
  - `release_id(riga: int) -> int`.
  - Contenuto di `data()`:
    - testo per le colonne 1–6: formato tradotto, stato tradotto, anno vuoto se
      `None`;
    - `DecorationRole` sulla colonna 0: `QPixmap` 48×48 da
      `cartella_dati / percorso_copertina`, cache in `QPixmapCache` con chiave
      `percorso`; se il file manca, un segnaposto grigio 48×48;
    - `ToolTipRole` sulla colonna 6: `errore_discogs` se lo stato è `errore`
      (colonna aggiunta nel Task 1).
  - Ordinamento: con un `QSortFilterProxyModel` nella finestra (Task 11), non nel
    modello.

- [ ] **Passo 1:** scrivere i test che falliscono.
  - Con 3 righe: `rowCount() == 3`, `columnCount() == 7`.
  - La cella (0, 4) contiene "Cassetta" per una copia `Cassette`.
  - La cella (0, 6) contiene "Da inviare".
  - Una copia senza file copertina, o con file cancellato, produce un `QPixmap`
    48×48 non nullo, senza eccezioni (Focus della revisione 5).
  - Prestazioni: 10.000 righe da `cerca_copie` più `imposta_righe` in meno di
    0,3 s, più la lettura di `data()` per le prime 50 righe visibili.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 4: Pannello dei filtri

**File:** creare `src/discoteca/ui/pannello_filtri.py`; test
`tests/ui/test_pannello_filtri.py`.

**Interfacce:**
- Produce: `class PannelloFiltri(QWidget)`.
  - Segnale `filtri_cambiati = Signal(dict)`.
  - `imposta_cartelle(cartelle: list[int]) -> None`.
  - `filtri() -> dict`: chiavi pronte per `cerca_copie(**filtri)`, cioè `testo`,
    `formati` (lista o `None`), `stato_discogs` (str o `None`),
    `cartella_discogs` (int o `None`), `includi_cestino` (bool).
  - Contenuto:
    - casella di ricerca (`QLineEdit`, segnaposto "Cerca artista, titolo, brano,
      etichetta…") con `QTimer` a colpo singolo di 150 ms;
    - 3 caselle di spunta "Vinile", "CD", "Cassetta" (nessuna spuntata significa
      tutti i formati);
    - menu "Stato Discogs" con "Tutti" più i 5 stati tradotti;
    - menu "Cartella Discogs" con "Tutte" più i numeri;
    - casella di spunta "Mostra cestino".
  - **Ruling di progetto:** il filtro "Genere" dello schizzo §8.4 è rimandato.
    `cerca_copie` non filtra per genere, e aggiungerlo vuol dire un'altra modifica
    al repository; resta come miglioria successiva. Il filtro per scaffale passa per
    la ricerca testuale solo se aggiunto al testo FTS; qui è escluso.

- [ ] **Passo 1:** scrivere i test che falliscono.
  - Spuntare "Cassetta" emette subito `{"formati": ["Cassette"], ...}`.
  - Scrivere "batt" con `QTest.keyClicks` produce una sola emissione dopo che
    l'attesa è scaduta. Per non dipendere dal tempo reale si usa `QTest.qWait(200)`.
  - Il menu stato su "Errore invio" dà `stato_discogs == "errore"`.
  - Lo stato iniziale di `filtri()` è uguale a
    `{"testo": "", "formati": None, "stato_discogs": None, "cartella_discogs": None, "includi_cestino": False}`.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 5: Scheda in sola lettura

**File:** creare `src/discoteca/ui/scheda.py`; test `tests/ui/test_scheda.py`.

**Interfacce:**
- Consuma: `carica_release`, `leggi_copia`, `testi`.
- Produce: `class Scheda(QWidget)`.
  - Segnali:
    - `modifica_richiesta = Signal(int)`
    - `elimina_richiesta = Signal(int)`
    - `cambia_edizione_richiesta = Signal(int)`
    - `ripristina_richiesta = Signal(int)`
  - `mostra(conn, copia_id: int, cartella_dati: Path) -> None`
  - `svuota() -> None`
- Contenuto, dall'alto:
  - copertina in un `QLabel` 500×550 massimo; il file locale oppure il segnaposto
    "Nessuna copertina";
  - "Artista — Titolo" in grande;
  - "Etichetta · Catno" (tutte le etichette, separate da " / ");
  - "Paese · Anno";
  - formati: nome tradotto più descrizioni, per esempio "CD — Album, Reissue";
  - tracce: posizione, titolo, durata; le righe `heading` in grassetto;
  - identificativi: solo `Barcode` e `Matrix / Runout`;
  - generi e stili;
  - riquadro "La mia copia":
    - stato supporto, stato copertina, valutazione;
    - scaffale, prezzo con valuta, data e luogo d'acquisto;
    - note;
    - stato Discogs tradotto, più l'errore se presente;
  - link "Apri su Discogs", solo se c'è `discogs_id`;
  - pulsanti "Modifica", "Cambia edizione", "Elimina". Se la copia è nel cestino
    c'è solo "Ripristina".

- [ ] **Passo 1:** scrivere i test che falliscono, con la release completa del
  Piano 1 salvata e una copia con scaffale "B3".
  - Il testo complessivo della scheda (unione dei `QLabel`, letti con
    `findChildren(QLabel)`) contiene "Lucio Dalla & Francesco De Gregori",
    "Banana Republic", "PL 31466", "Italy · 1979", "Un gelato al limon", "B3" e
    "Su Discogs".
  - Il link contiene `https://www.discogs.com/release/1234567`.
  - Una release senza `discogs_id` non ha il link.
  - Copertina mancante: si vede il segnaposto, senza errori.
  - Il clic su "Elimina" emette `elimina_richiesta(copia_id)`.
  - Una copia nel cestino mostra solo "Ripristina".
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare con `QScrollArea`, `QFormLayout` per la copia e
  `QLabel.setOpenExternalLinks(True)` per il link.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 6: Modulo della copia, modifica ed eliminazione

**File:**
- Creare: `src/discoteca/ui/modulo_copia.py`, `src/discoteca/ui/dialogo_elimina.py`
- Test: `tests/ui/test_modulo_copia.py`

**Interfacce:**
- Consuma: `modifica_copia`, `elimina_copia`, `leggi_copia`, `testi`.
- Produce:
  - `class ModuloCopia(QWidget)`.
    - Campi:
      - stato supporto (`QComboBox` con "" più `SCALA_SUPPORTO`);
      - stato copertina ("" più `SCALA_COPERTINA`);
      - valutazione (0–5, dove 0 significa nessuna);
      - scaffale, prezzo (`QDoubleSpinBox`), valuta (predefinita "EUR"), data
        d'acquisto (`QLineEdit` AAAA-MM-GG, vuota ammessa), luogo, note
        (`QPlainTextEdit`).
    - `valori() -> dict`: chiavi nei nomi delle colonne di `copia`; i vuoti
      diventano `None`; la valutazione 0 diventa `None`.
    - `imposta(valori: dict) -> None`
    - `mantieni_per_sessione() -> dict`: solo `scaffale`, `stato_supporto`,
      `stato_copertina`, `valuta`.
  - `class DialogoModifica(QDialog)`, con `__init__(conn, copia_id: int)`.
    "Salva" chiama `modifica_copia(conn, copia_id, valori)` e `accept()`.
  - `chiedi_eliminazione(genitore, ha_istanza_discogs: bool) -> str | None`.
    - Restituisce `"locale"`, `"anche_discogs"` oppure `None` se annullato.
    - Il pulsante "Elimina anche da Discogs" compare solo se c'è un'istanza.
    - Testo: "Vuoi eliminare il disco solo dal catalogo locale o anche dalla tua
      collezione Discogs? In locale finisce nel cestino e puoi recuperarlo."

- [ ] **Passo 1:** scrivere i test che falliscono.
  - Dopo `imposta` con `{"stato_supporto": "Very Good Plus (VG+)", "scaffale": "A1", "valutazione": None}`,
    `valori()` restituisce gli stessi valori, con `note is None` e
    `prezzo_pagato is None` (prezzo 0 vuol dire nessun prezzo).
  - Una data non valida ("31/12/2026") rende "Salva" disattivato e mostra il messaggio
    "Data nel formato AAAA-MM-GG".
  - In `DialogoModifica`, cambiare lo stato supporto e salvare porta la copia a
    `da_inviare`, con un'operazione `aggiorna_campi`.
  - `chiedi_eliminazione` ha 2 pulsanti d'azione con istanza Discogs, 1 senza.
    Nei test si apre il dialogo, si trova il pulsante per testo e si fa clic con
    `QTimer.singleShot(0, …)`.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 7: Nuovo disco — ricerca e scelta del candidato

**File:** creare `src/discoteca/ui/nuovo_disco.py` (prima parte); test
`tests/ui/test_nuovo_disco_ricerca.py`.

**Interfacce:**
- Consuma: `esegui` (Task 2), `cerca_candidati`, `dettaglio_candidato`,
  `compatibile`, `Candidato`, `EsitoRicerca`, `Archivio`.
- Produce: `class FinestraNuovoDisco(QDialog)`.
  - Costruttore: `__init__(archivio: Archivio, discogs, mb, genitore=None)`.
    `discogs` può essere `None` se manca il token: in quel caso la ricerca passa
    un client nullo che restituisce sempre `[]`.
  - Contenuto, dall'alto:
    - campo "Codice a barre" con il focus all'apertura; Invio avvia la ricerca;
    - campo "N. catalogo o artista e titolo" con il pulsante "Cerca";
    - avviso giallo nascosto (`QLabel`) per "Hai già questo disco (N copie)" e per
      gli avvisi delle fonti;
    - lista dei candidati (`QListWidget`, modalità icone grandi: miniatura,
      "Artista — Titolo", "Etichetta · Catno · Paese · Anno · Formato",
      fonte);
    - riquadro "Confronta con il mio disco": campi "Matrice" e "Paese" con il
      pulsante "Confronta";
    - pulsanti "Usa questa edizione" (predefinito, attivato da Invio) e
      "Non trovato: inserisci a mano".
  - Metodi e attributi:
    - `avvia_ricerca(codice: str = "", testo: str = "") -> None`. Assegna un
      numero progressivo `self._ricerca_n`; un risultato con numero diverso
      dall'ultimo viene ignorato (Focus della revisione 1).
    - `candidati() -> list[Candidato]`
    - `ultimo_esito: EsitoRicerca | None`
    - `confronta(matrice: str, paese: str) -> list[bool]`. Scarica in background
      il dettaglio dei candidati Discogs che non lo hanno ancora (cache per
      `id_fonte`), poi evidenzia in verde i compatibili e in grigio gli altri.
    - `release_scelta: ReleaseDati | None`, valorizzata da "Usa questa edizione"
      dopo il dettaglio in background.
    - Segnale `edizione_scelta = Signal(object)`, con la `ReleaseDati`.
  - **Miniature dei candidati:** scaricate in background con `requests` dalla
    `url_copertina`, una per volta; se lo scaricamento fallisce resta il
    segnaposto.
  - La lista si seleziona da tastiera; il primo candidato è selezionato in
    automatico, ma non scelto: serve Invio o il clic.

- [ ] **Passo 1:** scrivere i test che falliscono, con client finti come nei test del
  Piano 1 (spostati in `tests/ui/conftest.py`). Per i test l'esecuzione in background
  è resa sincrona con `QThreadPool.globalInstance().waitForDone()` e
  `QApplication.processEvents()`.
  - Un codice con un risultato Discogs: la lista ha 1 elemento ed è selezionato, ma
    `release_scelta is None` finché non si preme Invio.
  - Dopo Invio, `release_scelta.discogs_id == 1234567` ed `edizione_scelta` è
    emesso una volta.
  - Due ricerche di seguito con un client finto lento sulla prima (risponde dopo
    la seconda): restano i risultati della seconda (Focus della revisione 1).
  - Un codice già posseduto mostra l'avviso con "Hai già questo disco"
    (Focus della revisione 4); "Usa questa edizione" resta attivo.
  - Senza client Discogs (`discogs=None`): la ricerca usa MusicBrainz e la lista
    mostra la fonte "MusicBrainz" (Focus della revisione 3).
  - `confronta("dmm 1a", "")` su due candidati (uno con la matrice e uno senza)
    dà `[True, False]`.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 8: Nuovo disco — completamento, salvataggio, modalità sessione e inserimento manuale

**File:**
- Modificare: `src/discoteca/ui/nuovo_disco.py`
- Creare: `src/discoteca/ui/manuale.py`
- Test: `tests/ui/test_nuovo_disco_salva.py`

**Interfacce:**
- Consuma: `ModuloCopia` (Task 6), `salva_nuovo_disco`, `elabora_coda`,
  `campi_da_json`, `Config`.
- Produce, in `FinestraNuovoDisco`:
  - Dopo `edizione_scelta` la finestra passa alla pagina 2 (`QStackedWidget`):
    - riassunto dell'edizione: copertina, "Artista — Titolo", etichetta, catno;
    - `ModuloCopia` precompilato con i valori della sessione;
    - pulsanti "Salva" (predefinito), "Salva e nuovo" (Ctrl+Invio) e
      "Indietro".
  - `salva() -> int`:
    - scarica la copertina se c'è un URL (Discogs `images` primaria, MusicBrainz
      `url_copertina`); se fallisce prosegue senza;
    - chiama `salva_nuovo_disco`;
    - avvia in background `elabora_coda` su una connessione del thread di lavoro;
    - restituisce `copia_id`;
    - emette `disco_salvato = Signal(int)`.
  - "Salva e nuovo":
    - torna alla pagina 1 con il campo codice svuotato e con il focus;
    - `ModuloCopia` riceve `mantieni_per_sessione()` del disco appena salvato.
  - "Non trovato: inserisci a mano" apre `DialogoManuale`.
- Produce in `manuale.py`: `class DialogoManuale(QDialog)`.
  - Campi:
    - titolo e artista (obbligatori);
    - anno;
    - formato (`QComboBox` modificabile con "Vinyl", "CD", "Cassette");
    - descrizioni del formato (testo libero separato da virgole);
    - etichetta, catno;
    - codice a barre, precompilato dall'ultima ricerca;
    - note di stampa.
  - `release() -> ReleaseDati`, con `fonte="manuale"` e il codice come
    identificativo `Barcode` se presente.
  - "Avanti" emette lo stesso `edizione_scelta` e porta alla pagina 2.

- [ ] **Passo 1:** scrivere i test che falliscono.
  - Scelta l'edizione, impostato scaffale "C2" e premuto "Salva":
    - c'è 1 copia `da_inviare`, con scaffale "C2";
    - `elabora_coda` è stato chiamato con il client finto, che registra
      `aggiungi_a_collezione(1234567, 1)`;
    - la copia diventa `sincronizzato`.
  - Con "Salva e nuovo":
    - la pagina corrente è 1 e il campo codice è vuoto e ha il focus;
    - lo scaffale del modulo è ancora "C2".
  - Il manuale senza titolo ha "Avanti" disattivato.
  - Il manuale con titolo "Nastro", artista "Ignoto" e codice "8012345678906"
    porta alla pagina 2; dopo il salvataggio la copia è `non_su_discogs` e
    `copie_per_barcode("8012345678906")` la trova.
  - Una copertina il cui scaricamento solleva un'eccezione non impedisce il
    salvataggio.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 9: Impostazioni e primo avvio

**File:** creare `src/discoteca/ui/impostazioni.py`; test
`tests/ui/test_impostazioni.py`.

**Interfacce:**
- Consuma: `Config`, `carica_config`, `salva_config`, `ClientDiscogs.identita`,
  `ClientDiscogs.cartelle`.
- Produce:
  - `class DialogoImpostazioni(QDialog)`.
    - Costruttore: `__init__(config: Config, fabbrica_client=ClientDiscogs, genitore=None)`.
    - Campi:
      - token (`QLineEdit` in modalità password, con il pulsante "Mostra");
      - pulsante "Verifica";
      - etichetta dell'esito: "Collegato come <username>" oppure l'errore;
      - utente (sola lettura, riempito dalla verifica);
      - cartella per i nuovi dischi (`QComboBox`, riempito da `cartelle()` dopo la
        verifica; predefinita la cartella con id 1, "Uncategorized").
    - `config_risultante() -> Config`
    - "Salva" è attivo solo dopo una verifica riuscita, o se il token è vuoto: in
      quel caso Discogs resta disattivato.
    - Testo d'aiuto: "Il token si crea su discogs.com → Impostazioni → Sviluppatori.
      Viene salvato in chiaro nel file di configurazione di questo computer."
  - `client_da_config(c: Config) -> ClientDiscogs | None`: restituisce `None` se
    manca il token o l'utente.

- [ ] **Passo 1:** scrivere i test che falliscono, con una fabbrica finta.
  - Token "T" più "Verifica": l'utente diventa "frambro".
    - La fabbrica finta restituisce le cartelle 0 "All", 1 "Uncategorized" e
      5 "Cassette".
    - La combo mostra solo "Uncategorized" e "Cassette": la 0 "All" non accetta
      aggiunte.
    - `config_risultante()` è `Config("frambro", "T", 1)`.
  - Una verifica con `ErroreDiscogs(401, ...)` mostra il messaggio d'errore e lascia
    "Salva" disattivato.
  - Con il token vuoto "Salva" è attivo e `client_da_config` restituisce `None`.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare. La verifica gira in background con `esegui`.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 10: Import con avanzamento e pausa

**File:** creare `src/discoteca/ui/dialogo_import.py`; test
`tests/ui/test_dialogo_import.py`.

**Interfacce:**
- Consuma: `importa_collezione`, `Avanzamento`, `EsitoImport`, `esegui`, `Archivio`.
- Produce: `class DialogoImport(QDialog)`.
  - Costruttore: `__init__(archivio, client, titolo: str, genitore=None)`. Il titolo
    è "Importa collezione Discogs" oppure "Controlla novità su Discogs".
  - Contenuto:
    - etichetta della fase: "Lettura elenco: pagina 3 di 62" oppure
      "Dettagli: 120 di 6119";
    - barra di avanzamento;
    - tempo stimato: media degli ultimi 20 elementi, formato "circa 1 h 40 min";
    - pulsanti "Pausa" e "Chiudi".
  - `avvia() -> None`
  - `ferma() -> None`: imposta un `threading.Event` letto da `fermati`.
  - `in_corso() -> bool`
  - Segnale `concluso = Signal(object)`, con l'`EsitoImport`.
  - Alla fine mostra il riepilogo: "N dischi nuovi, M schede completate, K errori",
    con l'elenco degli errori in un `QPlainTextEdit` di sola lettura.
  - Dopo la pausa il pulsante diventa "Riprendi" e riavvia `importa_collezione`,
    che riparte da dove si era fermato.
  - **Chiusura durante l'import:** `closeEvent` chiama `ferma()`, attende la fine
    del lavoro corrente con `attendi_tutti(30000)` e poi chiude (Focus della
    revisione 2).

- [ ] **Passo 1:** scrivere i test che falliscono, con il client finto del Piano 1.
  - `avvia()`, poi l'attesa: `concluso` emesso con `copie_nuove == 3`, barra al
    100%, riepilogo che contiene "3 dischi nuovi".
  - Un client finto che, prima del dettaglio, imposta l'evento con `ferma()`:
    `esito.interrotto` è vero e il pulsante dice "Riprendi"; il clic completa
    l'import.
  - `close()` durante un import con client lento: niente eccezioni e
    `in_corso() is False` dopo la chiusura.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare.
- [ ] **Passo 4:** eseguire i test. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 11: Finestra principale

**File:** creare `src/discoteca/ui/finestra_principale.py`; test
`tests/ui/test_finestra_principale.py`.

**Interfacce:**
- Consuma: tutto quanto sopra, più `conta_da_inviare`, `elabora_coda`,
  `esporta_csv`, `ripristina_copia`, `cambia_edizione`, `cartelle_usate`.
- Produce: `class FinestraPrincipale(QMainWindow)`.
  - Costruttore: `__init__(archivio: Archivio, config: Config, fabbrica_client=ClientDiscogs, mb=None)`.
  - **Disposizione:** `QSplitter` con `PannelloFiltri` (circa 220 px), poi un
    `QTableView` su un `QSortFilterProxyModel` sopra `ModelloElenco`, poi `Scheda`
    (circa 520 px). Le proporzioni si salvano in `QSettings`.
  - **Menu Archivio:**
    - "Nuovo disco…" (Ctrl+N)
    - "Importa collezione Discogs…"
    - "Controlla novità su Discogs…"
    - "Invia ora a Discogs"
    - "Esporta CSV per Discogs…"
    - "Impostazioni…"
    - "Esci"
  - **Barra di stato:** "N dischi" e, se ce ne sono, "M da inviare a Discogs".
    Il clic su quest'ultima filtra per stato "Da inviare".
  - **All'avvio:**
    - se `client_da_config(config)` è `None`, apre le impostazioni (Focus della
      revisione 3);
    - altrimenti, se il database non ha copie, propone l'import con il messaggio
      "La collezione locale è vuota. Vuoi importare i tuoi N dischi da Discogs?";
    - se la coda non è vuota, la invia in background.
  - **Selezione di una riga:** `Scheda.mostra`.
  - **Segnali della scheda:**
    - modifica → `DialogoModifica`, poi ricarica;
    - elimina → `chiedi_eliminazione`, poi `elimina_copia`, ricarica e accoda
      l'invio;
    - cambia edizione → `FinestraNuovoDisco` in modalità "solo scelta", poi
      `cambia_edizione`;
    - ripristina → `ripristina_copia`; se la copia ha un'edizione Discogs e lo
      stato è `non_su_discogs`, chiede "Vuoi riaggiungerla alla collezione
      Discogs?" e con il sì accoda `aggiungi`.
  - `ricarica() -> None`: legge `cerca_copie(**pannello.filtri())` sulla connessione
    del thread principale e mantiene la selezione per `copia_id`.
  - `closeEvent`: `attendi_tutti(30000)`, poi `archivio.chiudi_tutte()`.
  - `FinestraNuovoDisco` riceve il parametro `solo_scelta: bool = False`: se è vero,
    dopo `edizione_scelta` si chiude con `accept()` senza la pagina 2 (modifica al
    Task 7).

- [ ] **Passo 1:** scrivere i test che falliscono, con l'archivio su `tmp_path`, 3
  copie salvate e una fabbrica di client finta.
  - Avvio senza token: le impostazioni sono state richieste. Si verifica con un
    finto `DialogoImpostazioni` iniettato tramite un attributo di classe
    `classe_impostazioni`.
  - La tabella ha 3 righe e la barra di stato contiene "3 dischi".
  - Selezionare la riga 0 riempie la scheda con quel titolo.
  - Filtrare per "Cassetta" lascia 1 riga.
  - Elimina con scelta "locale": restano 2 righe; con "Mostra cestino" la copia
    ricompare; ripristinata, torna fra le righe normali.
  - "Esporta CSV" verso un percorso scelto (dialogo dei file sostituito con un
    attributo iniettabile) crea il file con l'intestazione Discogs.
  - Con 1 operazione in coda la barra contiene "1 da inviare a Discogs"; dopo
    "Invia ora", con il client finto, la scritta scompare.
- [ ] **Passo 2:** eseguire i test. Atteso: FAIL.
- [ ] **Passo 3:** implementare. Per i dialoghi modali si usano attributi di classe
  sostituibili nei test (`classe_impostazioni`, `classe_nuovo_disco`,
  `scegli_file_salvataggio`).
- [ ] **Passo 4:** eseguire `pytest -q`, l'intera suite. Atteso: PASS.
- [ ] **Passo 5:** commit.

---

### Task 12: Avvio con un clic e istruzioni

**File:**
- Creare: `scripts/avvia_windows.bat`, `scripts/avvia_macos.command`,
  `discoteca/LEGGIMI.md`
- Test: `tests/test_avvio.py`

**Interfacce:**
- **Script di avvio.** Alla prima esecuzione:
  - creano `.venv` accanto al progetto;
  - installano il progetto con `pip install -e .`;
  - poi eseguono `python -m discoteca`.

  Si basano su Python 3.12 o successivo già installato, scaricato da python.org.
  `.command` va reso eseguibile.
- **`LEGGIMI.md`:**
  - installazione di Python;
  - doppio clic sullo script;
  - dove si trovano dati e backup;
  - come creare il token Discogs;
  - avvertenza macOS (clic destro → Apri);
  - lettore USB: deve essere configurato come tastiera con l'invio finale. Molti
    lettori lo sono già; se le cifre escono sbagliate, il layout del lettore va
    impostato su quello della tastiera del computer.
- **Ruling:** il programma installabile (PyInstaller) richiede un pacchetto di
  terzi e va costruito su ciascun sistema: resta fuori da questo piano, da
  approvare a parte.

- [ ] **Passo 1:** scrivere il test che fallisce: `python -m discoteca --verifica`
  (nuovo argomento) esce con codice 0 dopo aver creato l'archivio in
  `DISCOTECA_DATI=tmp_path`, senza aprire finestre. È il controllo che lo script
  di avvio usa dopo l'installazione.
- [ ] **Passo 2:** eseguire il test. Atteso: FAIL.
- [ ] **Passo 3:** implementare `--verifica` in `app.main`, poi gli script e
  `LEGGIMI.md`.
- [ ] **Passo 4:** eseguire `pytest -q`. Atteso: tutto PASS.
- [ ] **Passo 5:** commit.

---

## Collaudo a carico dell'utente, alla fine del Piano 2

Su Windows e su macOS:

1. Doppio clic sullo script di avvio. Atteso: si apre la finestra Impostazioni.
2. Inserire il token, premere "Verifica" e salvare. Atteso: compare la proposta di
   import dei 6.119 dischi.
3. Avviare l'import, mettere in pausa dopo qualche minuto, chiudere l'app,
   riaprirla e riprendere. Atteso: riparte senza duplicati.
4. "Nuovo disco": leggere 5 CD con il lettore, in modalità "Salva e nuovo".
   Atteso:
   - meno di 15 secondi per CD con un solo candidato;
   - i dischi compaiono su discogs.com nella cartella scelta.
5. Modificare lo stato di un disco. Atteso: la modifica compare su Discogs.
6. Eliminare un disco con "anche da Discogs". Atteso: sparisce dalla collezione
   Discogs.
7. Verificare la leggibilità della scheda con una copertina di cassetta
   (verticale) e una di CD.
