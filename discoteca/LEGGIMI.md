# Discoteca

Catalogo locale di vinili, CD e cassette, collegato alla tua collezione Discogs.
Funziona su Windows e macOS. Tutto quello che usa è gratuito.

## 0. La via più semplice: il programma già pronto

Non serve installare Python.

1. Apri https://github.com/francescoambruosi/apps/actions e scegli l'esecuzione più
   recente di **"Eseguibili Discoteca"** con il segno verde.
2. In fondo alla pagina, nella sezione **Artifacts**, scarica il pacchetto giusto:

   | Pacchetto | Per |
   |---|---|
   | `Discoteca-macOS-AppleSilicon` | Mac con chip M1, M2, M3, M4… |
   | `Discoteca-macOS-Intel` | Mac con processore Intel |
   | `Discoteca-Windows` | PC Windows a 64 bit |

   Su macOS serve la versione 14 (Sonoma) o successiva. Lo scaricamento richiede di
   aver fatto l'accesso a GitHub, e i pacchetti restano disponibili 90 giorni.
3. Estrai il file `.zip`. GitHub lo consegna dentro un altro `.zip`: estrai anche quello.

**macOS:**
1. Sposta `Discoteca.app` nella cartella Applicazioni.
2. Al primo avvio macOS lo blocca, perché il programma non è firmato (la firma Apple
   costa 99 $ l'anno).
3. Vai in **Impostazioni di Sistema → Privacy e sicurezza**, scorri in basso e premi
   **"Apri comunque"**.
4. Serve una volta sola.

**Windows:**
1. Apri la cartella `Discoteca` e fai doppio clic su `Discoteca.exe`.
2. Se compare "Windows ha protetto il PC", premi **Ulteriori informazioni → Esegui comunque**.
3. Tieni insieme tutta la cartella: `Discoteca.exe` da solo non funziona.
   Per comodità crea un collegamento sul desktop.

Dati, copertine, backup e token sono nella stessa cartella dati usata dagli script
(vedi "Dove sono i dati"): puoi passare da uno all'altro senza perdere nulla.

**Costruire l'app sul proprio Mac** (se il pacchetto da GitHub manca o non parte):
dopo aver installato Python (punto 1), clic destro su `scripts/costruisci_macos.command`
→ Apri. In qualche minuto lo script esegue i test, costruisce Discoteca.app e la verifica;
alla fine apre la finestra con l'app pronta, da trascinare in Applicazioni (chiudi prima
Discoteca se è aperta). Una copia compressa resta in `Discoteca-macOS.zip`. Il lavoro si
svolge sul disco interno, in `~/Library/Caches/Discoteca-costruzione`: il progetto può stare
anche su un disco esterno. Un'app costruita sul proprio Mac non mostra l'avviso di sicurezza
al primo avvio.

Se preferisci partire da Python, segui i punti 1 e 2.

## 1. Installa Python (una volta sola)

1. Scarica Python 3.12 o più recente da https://www.python.org/downloads/
2. Installalo.
   - **Windows:** nella prima schermata spunta **"Add python.exe to PATH"**.
   - **macOS:** apri il file `.pkg` e segui le istruzioni.

## 2. Avvia Discoteca

Apri la cartella `discoteca`, poi la sottocartella `scripts`.

- **Windows:** doppio clic su `avvia_windows.bat`.
- **macOS:** la prima volta usa **clic destro → Apri** su `avvia_macos.command`,
  poi conferma con **Apri**. macOS blocca i file scaricati da Internet: questo passo
  serve una sola volta. Dalle volte successive basta il doppio clic.

Alla prima esecuzione lo script lavora per qualche minuto e serve Internet:
- crea un ambiente Python separato (`.venv`) accanto al programma;
- installa i componenti necessari;
- controlla che tutto funzioni.

Poi si apre la finestra. Dalle volte successive l'apertura è immediata.

## 3. Collega Discogs

Al primo avvio si aprono le **Impostazioni**.

1. Su discogs.com vai in **Impostazioni → Sviluppatori**
   (https://www.discogs.com/settings/developers).
2. Premi **Genera un nuovo token**.
3. Copia il token nel campo **Token Discogs** e premi **Verifica**.
   Comparirà "Collegato come <il tuo utente>".
4. Scegli la **cartella per i nuovi dischi** (di solito "Uncategorized") e premi **Salva**.

Il token è salvato in chiaro nel file `config.json` della cartella dati di questo
computer. Non va condiviso: chi lo ha può modificare la tua collezione. Se pensi che
qualcuno lo abbia visto, rigeneralo su Discogs e inseriscilo di nuovo qui.

Senza token Discogs resta disattivato. Puoi comunque:
- cercare i dischi su MusicBrainz;
- inserirli a mano.

## 4. Primo import

Con il catalogo locale vuoto, Discoteca propone di importare la collezione Discogs.

- L'import procede a 60 richieste al minuto, il limite di Discogs: con circa 6.000
  dischi servono alcune ore.
- Puoi mettere in **Pausa**, oppure chiudere il programma: alla volta successiva
  (**Archivio → Importa collezione Discogs**) riprende da dove era arrivato.

## 5. Aggiungere un disco

**Archivio → Nuovo disco** (Ctrl+N; su macOS Cmd+N).

1. Scansiona il codice a barre, oppure digitalo e premi **Invio**.
2. Controlla l'edizione proposta e premi di nuovo **Invio** per confermarla.
   - Se le edizioni sono più d'una, usa le frecce per scegliere.
   - **Confronta** con la matrice incisa vicino al centro del disco evidenzia in
     verde le edizioni compatibili.
3. Compila i dati della tua copia (stato, scaffale, prezzo…) e premi:
   - **Salva**;
   - oppure **Salva e nuovo** (Ctrl+Invio; su macOS Cmd+Invio), che passa subito al disco successivo
     mantenendo scaffale e stati.

Il disco va subito nel catalogo locale e poi, in background, nella tua collezione
Discogs. Se Discogs non risponde, la barra in basso mostra "N da inviare a Discogs":
Discoteca riprova al prossimo avvio, oppure subito con **Archivio → Invia ora a Discogs**.

### Cercare per artista o per musicista

Sotto la casella di ricerca, il menu **Cerca in** sceglie dove cercare:
- **Tutto**: artista, titolo, brani, etichetta e note, come sempre;
- **Artista**: solo l'artista del disco. "Davis" trova i dischi di Miles Davis, non quelli
  con un brano intitolato "Davis";
- **Musicista**: tutti i dischi in cui compare quella persona, sia come artista sia tra i
  musicisti indicati da Discogs.

Per artista e musicista bastano anche pezzi di parola e l'ordine non conta: "carter ron",
"ron cart" e "Ron Carter" trovano lo stesso musicista. Gli accenti non contano.

Discoteca ricorda la voce di **Cerca in** scelta l'ultima volta, anche dopo la chiusura.
Con **Tutto** le parole possono stare in punti diversi del disco: "Ron Carter" trova anche un
disco le cui note citano Linda Ronstadt e Valerie Carter. Per una persona usa **Musicista**.

La prima volta che apri questa versione, Discoteca prepara l'elenco delle persone di tutti
i dischi: con circa 10.000 dischi possono servire una decina di secondi prima che la
finestra compaia. Succede una volta sola.

### Musicisti nella scheda

Per i dischi presi da Discogs la scheda mostra il riquadro **Musicisti**: un elenco
unico per tutto il disco, con lo strumento accanto a ogni nome.
- L'elenco unisce i crediti scritti per il disco e quelli scritti traccia per traccia.
- Produzione, tecnici, grafica, foto e autori dei brani non compaiono: solo chi suona o canta.
- Gli strumenti più comuni sono tradotti in italiano; gli altri restano col nome usato da Discogs.
- Se un disco non ha il riquadro, su Discogs non ha musicisti indicati, oppure il
  dettaglio non è ancora stato scaricato: rilancia **Archivio → Importa collezione Discogs**.
- I dischi presi da MusicBrainz o inseriti a mano non hanno questo elenco.

### Lettore di codici a barre USB

Funziona qualsiasi lettore che si comporta come una tastiera:
- il lettore "digita" il codice e poi preme Invio da solo;
- molti lettori sono già configurati così;
- se le cifre escono sbagliate (per esempio simboli al posto dei numeri), imposta il
  layout del lettore uguale a quello della tastiera del computer (italiano). Lo si fa
  con i codici di configurazione nel manuale del lettore.

## Dove sono i dati

| Sistema | Cartella |
|---|---|
| Windows | `C:\Users\<utente>\AppData\Local\Discoteca` |
| macOS | `~/Library/Application Support/Discoteca` |

Dentro trovi:

| File o cartella | Contenuto |
|---|---|
| `discoteca.sqlite` | il catalogo |
| `copertine/` | le copertine ridotte |
| `backup/` | una copia del catalogo fatta all'avvio, al massimo una al giorno; restano le ultime 10 |
| `config.json` | utente e token Discogs |
| `discoteca.log` | il registro degli errori |

Per spostare il catalogo su un altro computer basta copiare l'intera cartella.

## Esportare per Discogs

**Archivio → Esporta CSV per Discogs** crea un file con i dischi non ancora presenti
nella tua collezione Discogs, nel formato accettato dall'importazione CSV di Discogs.
