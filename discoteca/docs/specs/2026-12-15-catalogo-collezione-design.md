# Discoteca — catalogo locale di vinili, CD e cassette

Documento di progetto · 15 dicembre 2026 · stato: **approvato dall'utente**

## 1. Scopo e motivazione

Applicazione desktop locale per catalogare una collezione personale di vinili, CD e
cassette. Una parte della collezione è già su Discogs.

Perché un catalogo locale invece del solo Discogs (lettura del progettista, da confermare):

- consultazione offline e veloce;
- campi personali che Discogs non ha (scaffale, prezzo, acquisto);
- supporti assenti o mal catalogati su Discogs (cassette, rarità).

Discogs resta allineato. L'**archivio di riferimento è quello locale**: ogni nuovo
inserimento entra prima nel database locale e poi viene aggiunto alla collezione Discogs.

## 2. Obiettivi

1. **Import iniziale** della collezione Discogs esistente nel database locale.
2. **Inserimento guidato da codice a barre**, con lettore ottico USB opzionale.
   Inserimento manuale sempre possibile.
3. **Verifica dell'edizione prima del salvataggio.** L'utente identifica l'edizione
   Discogs esatta (`release_id`) prima di completare la scheda. Così, a scheda chiusa,
   il disco si invia a Discogs senza ambiguità.
4. **Invio a Discogs** di ogni nuovo disco: aggiunta alla collezione con stato del
   disco, stato della copertina e note.
5. **Consultazione**: elenco filtrabile e ordinabile con miniature, scheda di dettaglio
   leggibile con copertina grande, tracce, dati di stampa e campi personali.
6. **Seconda fonte pubblica**: MusicBrainz e Cover Art Archive, usati quando Discogs
   non trova nulla.

## 3. Non obiettivi

- Nessuna sincronizzazione bidirezionale automatica. Il flusso locale → Discogs copre
  aggiunte, modifiche ed eliminazioni (§8.5). Il flusso Discogs → locale si limita
  all'import iniziale e al comando manuale "controlla novità su Discogs", che importa
  solo i dischi mancanti. Le modifiche fatte direttamente su Discogs a dischi già
  presenti in locale **non** vengono riportate in locale.
- Nessuna creazione di nuove edizioni nel catalogo Discogs (le API non lo consentono).
- Niente quotazioni di mercato, compravendita o marketplace.
- Niente multiutente, rete o server: un solo utente, un solo PC.

## 4. Anti-obiettivi (fallimento anche se "funziona")

- Locale e Discogs che divergono senza che l'utente se ne accorga: ogni invio fallito
  deve restare visibile.
- Un disco inviato a Discogs con l'edizione sbagliata perché scelta in automatico.
  La scelta finale dell'edizione è **sempre** dell'utente.
- Un inserimento più lento che su Discogs dal sito: l'aggiunta con codice a barre
  deve richiedere pochi secondi per disco.
- Dati Discogs persi perché non previsti dallo schema (vedi approccio C).

## 5. Vincoli

- Solo strumenti gratuiti e pubblici.
- **Piattaforme:** Windows e macOS, stesso codice. Lo sviluppo e i test automatici
  girano su Linux, con Qt in modalità `offscreen`. Il collaudo dell'interfaccia e del
  lettore ottico va fatto dall'utente su Windows e macOS.
- **Dimensione:** circa 10.000 dischi, di cui 6.119 già su Discogs. Restano da
  inserire circa 3.900 dischi, quasi tutti CD, poche cassette. Il flusso a codice a
  barre (§8.2) è quindi il lavoro principale dei prossimi mesi e va ottimizzato per
  la velocità. Requisiti:
  - elenco con 10.000 righe scorrevole;
  - filtro in meno di 200 ms;
  - avvio in pochi secondi.
- **Linguaggio:** Python 3.12 o successivo.
- **Interfaccia:** PySide6 (Qt 6, licenza LGPL).
- **Database:** SQLite (modulo standard `sqlite3`) con FTS5 per la ricerca testuale.
- **Rete:** `requests`.
- **Immagini:** Qt nativo. `Pillow` solo se serve.
- **Lettura da webcam:** `opencv-python` e `pyzbar`, opzionali, isolati in un modulo
  che si può non installare.
- **Discogs API:** token personale; circa 60 richieste al minuto da autenticati
  [probabile]. Va rispettata l'intestazione `X-Discogs-Ratelimit-Remaining`.
- **MusicBrainz API:** senza chiave, 1 richiesta al secondo, User-Agent identificativo
  obbligatorio.
- **Lingua:** italiano per interfaccia, commenti, documentazione e messaggi di commit.
- **Test:** suite `pytest`, scritta prima del codice. Le chiamate di rete nei test usano
  risposte registrate (fixture JSON), mai la rete reale.
- **Nessun pacchetto di terzi** oltre a quelli elencati, senza approvazione.

## 6. Approcci considerati per lo schema dati

| | Approccio | Pro | Contro |
|---|---|---|---|
| A | Solo tabelle normalizzate | ricerche e filtri puliti | ciò che non è previsto si perde |
| B | Solo JSON Discogs integrale | non si perde nulla | filtri lenti e complicati |
| **C** | **Tabelle normalizzate + JSON integrale accanto** | filtri veloci; dati futuri estraibili senza riscaricare | più spazio (qualche MB ogni 1000 dischi), salvataggio più articolato |

**Scelto: C** (decisione dell'utente). Le tabelle normalizzate sono una proiezione del
JSON: se il JSON c'è, le tabelle si possono rigenerare.

## 7. Modello dati (compatibile Discogs)

Due livelli, come su Discogs: **edizione** (`release`, il prodotto pubblicato) e
**copia** (`copia`, l'oggetto fisico posseduto). Più copie possono puntare alla stessa
edizione.

```
release                      -- un'edizione pubblicata
  id               INTEGER PK
  discogs_id       INTEGER UNIQUE NULL   -- release_id Discogs; NULL se non presente
  discogs_master_id INTEGER NULL
  mbid             TEXT NULL             -- id MusicBrainz, se noto
  titolo           TEXT
  artisti_testo    TEXT                  -- "Artista A & Artista B", per visualizzazione
  anno             INTEGER NULL
  paese            TEXT NULL
  note             TEXT NULL             -- note di stampa Discogs
  fonte            TEXT                  -- 'discogs' | 'musicbrainz' | 'manuale'
  json_fonte       TEXT NULL             -- risposta API integrale (approccio C)
  aggiornato_il    TEXT

artista(id, discogs_id NULL, nome, nome_ordinamento)
release_artista(release_id, artista_id, ruolo, join_testo, posizione)
etichetta(id, discogs_id NULL, nome)
release_etichetta(release_id, etichetta_id, catno)
formato(release_id, nome, quantita, descrizioni, testo)
      -- nome: Vinyl|CD|Cassette|...; descrizioni: 'LP, Album, 33 ⅓ RPM' come Discogs
identificativo(release_id, tipo, valore, descrizione)
      -- tipo: Barcode|Matrix / Runout|Label Code|Rights Society|...
      -- valore_norm: solo cifre per i codici a barre, per la ricerca
traccia(release_id, posizione, titolo, durata, tipo)
genere(release_id, nome)     stile(release_id, nome)
immagine(release_id, tipo, url, percorso_locale, larghezza, altezza)
      -- solo l'immagine principale, ridotta a riquadro 500×550

copia                        -- l'oggetto posseduto
  id               INTEGER PK
  release_id       INTEGER FK
  discogs_instance_id INTEGER NULL   -- istanza nella collezione Discogs
  discogs_folder_id   INTEGER NULL
  stato_supporto   TEXT NULL   -- scala Discogs: Mint (M), Near Mint (NM or M-),
  stato_copertina  TEXT NULL   --   Very Good Plus (VG+), Very Good (VG), Good Plus (G+),
                               --   Good (G), Fair (F), Poor (P); copertina anche
                               --   Generic, No Cover
  note             TEXT NULL
  valutazione      INTEGER NULL  -- 0..5 come Discogs
  scaffale         TEXT NULL     -- campi solo locali da qui in giù
  prezzo_pagato    REAL NULL
  valuta           TEXT NULL
  data_acquisto    TEXT NULL
  luogo_acquisto   TEXT NULL
  aggiunto_il      TEXT
  stato_discogs    TEXT   -- 'sincronizzato' | 'da_inviare' | 'da_rimuovere' | 'errore'
                          --   | 'non_su_discogs'
  errore_discogs   TEXT NULL
  eliminato_il     TEXT NULL     -- cestino (eliminazione logica)

operazione_discogs           -- coda degli invii, una riga per operazione
  id, copia_id, tipo ('aggiungi'|'aggiorna_campi'|'rimuovi'|'cambia_edizione'),
  dati_json, tentativi, ultimo_errore, creata_il, completata_il

ricerca_fts (FTS5): titolo, artisti, etichette, catno, tracce, note
```

Regole:

- `formato.nome`, le descrizioni e la scala degli stati usano **esattamente** i valori
  Discogs, così l'invio non richiede traduzioni. L'interfaccia può mostrarli in
  italiano, ma memorizza i valori Discogs.
- Lo stato della copia sul supporto e sulla copertina viene inviato a Discogs tramite i
  campi della collezione. Gli id dei campi vanno letti dall'account con l'endpoint dei
  campi della collezione, non scritti fissi nel codice.
- **Esportazione CSV di riserva** con le stesse colonne dell'export Discogs: Catalog#,
  Artist, Title, Label, Format, Rating, Released, release_id, CollectionFolder,
  Date Added, Collection Media Condition, Collection Sleeve Condition, Collection Notes.

## 8. Flussi principali

### 8.1 Import iniziale da Discogs

1. **Impostazioni.** L'utente inserisce username e token personale, e il programma
   verifica il token chiamando l'endpoint `identity`.
2. **Elenco della collezione.** Si scarica la collezione dalla cartella 0 ("All"),
   pagina per pagina, insieme a copie, cartelle e campi personalizzati.
3. **Dettaglio di ogni edizione.** Una richiesta per edizione, a velocità limitata,
   con la copertina principale scaricata in locale.
4. **Esecuzione in background.** L'import gira in un thread dedicato, con barra di
   avanzamento, tempo stimato e pulsante "pausa". È **ripristinabile**: lo stato è nel
   database, e se lo riavvii riparte dalle edizioni senza dettaglio.
5. **Esito.** Le copie importate risultano `sincronizzato`.

**Tempi e spazio (stime):**
- **Import dei dettagli:** 6.119 richieste a 60 al minuto, circa 1 ora e 45 minuti
  [probabile]. Pausa e ripresa restano requisiti.
- **Copertine.** Si salva **una sola versione ridotta**, contenuta in un riquadro
  500×550 px:
  - le proporzioni si mantengono, senza deformare e senza ritagliare: una copertina
    quadrata diventa 500×500, quella di una cassetta (verticale) resta alta 550;
  - formato JPEG, qualità intorno all'85%;
  - spazio stimato per 6.000 copertine: alcune centinaia di MB [congettura];
  - nessun originale salvato: dalla scheda, un link apre la pagina dell'edizione su
    Discogs;
  - la miniatura dell'elenco si ricava al volo dalla versione ridotta e resta in una
    cache in memoria, senza file separati.

### 8.2 Inserimento con verifica dell'edizione (flusso centrale)

1. **Avvio.** Dalla finestra "Nuovo disco" il campo codice è subito attivo. Il lettore
   USB scrive il codice e preme Invio. In alternativa si cerca per numero di catalogo o
   per artista e titolo.
2. **Codice già posseduto.** Se il codice corrisponde a una copia già in collezione,
   un avviso chiede se si tratta di un duplicato o di una seconda copia.
3. **Ricerca dei candidati.** Si cercano su Discogs per codice a barre. Se non ci sono
   risultati, si prova su Discogs come testo libero e poi su MusicBrainz.
4. **Confronto dei candidati.** I candidati compaiono affiancati, con copertina,
   artista e titolo, etichetta e numero di catalogo, paese, anno, formato con
   descrizioni, e codici matrice e runout.
   - Un filtro rapido per formato restringe la scelta.
   - Il pulsante "confronta con il mio disco" permette di digitare codice matrice o
     paese letti sul disco, ed evidenzia i candidati compatibili.
   - **Nessuna scelta automatica**, anche con un solo candidato: l'utente conferma.
5. **Completamento della scheda.** Scelta l'edizione, si scaricano i dettagli e la
   scheda si pre-compila. L'utente compila solo i campi della copia: stati, scaffale,
   prezzo, note.
6. **Salvataggio.** In un'unica transazione il disco entra nel database locale con
   `stato_discogs = 'da_inviare'`.
7. **Invio.** Subito dopo parte l'invio a Discogs: aggiunta alla cartella predefinita,
   poi impostazione dei campi stato e note. Se riesce, lo stato diventa `sincronizzato`
   e si salva `discogs_instance_id`. Se fallisce, lo stato diventa `errore` con il
   messaggio, e l'invio si riprova dalla coda.
8. **Disco non trovato su Discogs.** Si inserisce con i dati MusicBrainz o a mano, con
   `stato_discogs = 'non_su_discogs'`. Una vista dedicata elenca questi dischi, da
   ricontrollare in seguito.

**Modalità sessione** (requisito, non opzione), per gli inserimenti a raffica dei
circa 3.900 CD:
- dopo il salvataggio il campo codice torna subito attivo;
- scaffale e stati predefiniti restano quelli del disco precedente;
- l'invio a Discogs non blocca il disco successivo;
- con un solo candidato serve comunque la conferma, ma basta premere Invio;
- obiettivo: un CD con codice e un solo candidato in meno di 15 secondi, dalla lettura
  al salvataggio.

### 8.3 Coda di invio

- **Barra di stato:** indica "N dischi da inviare a Discogs".
- **All'avvio e su comando:** la coda si ritenta.
- **Esportazione CSV di riserva:** disponibile per le copie non sincronizzate.

### 8.4 Consultazione

```
┌──────────────┬─────────────────────────────────┬──────────────────────┐
│ FILTRI       │ [cerca: artista, titolo, brano] │  ┌────────────────┐  │
│ Formato      │ ▣ Artista   Titolo   Anno  Fmt  │  │   COPERTINA    │  │
│  ☐ Vinile    │ ▣ ...                           │  └────────────────┘  │
│  ☐ CD        │ ▣ ...                           │  Artista — Titolo    │
│  ☐ Cassetta  │                                 │  Etichetta · Catno   │
│ Genere       │                                 │  Paese · Anno        │
│ Scaffale     │                                 │  Tracce …            │
│ Stato Discogs│                                 │  La mia copia: VG+ … │
└──────────────┴─────────────────────────────────┴──────────────────────┘
```

- **Elenco:** vista a tabella con miniature (QTableView, modello e proxy di filtro).
  Deve restare scorrevole con 10.000 righe.
- **Scheda:** in sola lettura; il pulsante "modifica" apre il modulo.
- **Vista alternativa a griglia di copertine:** da valutare in un secondo momento,
  non nel primo rilascio.

### 8.5 Modifiche ed eliminazioni propagate a Discogs

**Modifica dei campi della copia condivisi con Discogs** (stato supporto, stato
copertina, note, valutazione, cartella):
- si salva in locale;
- la copia torna `da_inviare`;
- la coda aggiorna i campi dell'istanza Discogs;
- i campi solo locali (scaffale, prezzo, acquisto) non generano invii.

**Cambio di edizione** (era la stampa sbagliata):
- su Discogs non si può cambiare l'edizione di un'istanza [probabile];
- la coda quindi rimuove la vecchia istanza e aggiunge la nuova, riportando stati e
  note;
- è un'operazione in due passi: se il secondo fallisce, la copia resta in `errore`
  con il messaggio, e niente viene perso in locale.

**Eliminazione:**
- ogni volta l'app chiede: "Elimina solo dal catalogo locale" oppure "Elimina anche
  dalla collezione Discogs";
- nessuna eliminazione su Discogs senza questa scelta esplicita;
- in locale l'eliminazione è logica: la copia va nel "cestino", recuperabile, e la
  rimozione da Discogs passa dalla coda.

**Modifiche ai dati dell'edizione** (titolo, tracce...):
- sono modifiche solo locali;
- il catalogo Discogs non è modificabile dalle API.

## 9. Architettura (indicativa)

```
discoteca/
  app.py                 avvio
  db/        schema.sql, migrazioni, repository (unico punto che scrive SQL)
  fonti/     discogs.py, musicbrainz.py, limitatore.py (rate limit), mappatura.py
             (JSON → tabelle)
  servizi/   import_discogs.py, inserimento.py, coda_invio.py, export_csv.py
  ui/        finestra_principale.py, nuovo_disco.py, scheda.py, impostazioni.py
  scanner/   webcam.py (opzionale)
tests/       fixture JSON di Discogs e MusicBrainz, test per db, mappatura, servizi
```

- **L'interfaccia non chiama la rete direttamente.** I servizi girano in thread di
  lavoro e comunicano con l'interfaccia tramite segnali Qt.
- **`mappatura.py` è una funzione pura**: dal JSON Discogs (o MusicBrainz) produce le
  righe delle tabelle. È il cuore dell'approccio C e il più testato.
- **Dati utente** nella cartella dati dell'utente (QStandardPaths):
  `discoteca.sqlite`, `copertine/`, `backup/`.
- **Backup automatico** del database all'avvio, se l'ultimo ha più di 24 ore, con
  conservazione delle ultime N copie.

## 10. Lasciato al costruttore

- Nomi interni, struttura fine dei moduli, layout preciso delle finestre.
- Dimensioni di miniature e cache, numero di backup conservati.
- Strategia di migrazione dello schema (consigliato: tabella `versione_schema` più
  script numerati).
- Packaging come fase finale e separata. Con PyInstaller va costruito su ciascun
  sistema (niente compilazione incrociata). Su macOS l'app non sarà firmata, perché
  la firma Apple è a pagamento: al primo avvio serve "clic destro → Apri".
  L'alternativa è l'avvio da sorgente in un ambiente Python.

## 11. Scelte del progettista (da verificare in lettura)

- **Cartella Discogs per i nuovi dischi:** "Uncategorized" (id 1), modificabile nelle
  impostazioni.
- **Cartelle Discogs all'import:** il nome della cartella viene salvato sulla copia
  (`discogs_folder_id`) e si può filtrare per cartella. Non viene copiato nello
  scaffale.
- **Token Discogs:** salvato in chiaro nel file di configurazione nella cartella dati
  dell'utente. L'alternativa sicura (`keyring`) è un pacchetto di terzi, da approvare.
- **Webcam:** fuori dal primo rilascio. Il lettore USB funziona da subito, perché si
  comporta come una tastiera.
- **Verifica dell'edizione** (proposta dell'utente): integrata come passo obbligatorio
  dell'inserimento (§8.2, punti 4 e 5).

## 12. Questioni chiuse con l'utente

1. **Sistema operativo:** Windows e macOS.
2. **Modifiche locali:** vanno propagate a Discogs (§8.5). Per le eliminazioni la
   scelta "anche su Discogs" va fatta ogni volta (scelta del progettista).
3. **Dimensione:** circa 10.000 dischi.
