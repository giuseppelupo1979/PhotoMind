# Architettura e decisioni — MVP 0.1

## Edizione Mac autonoma 0.4

Il bundle contiene un eseguibile Swift/AppKit, una WKWebView di sistema, un interprete CPython 3.13 arm64 rilocabile, i pacchetti bloccati, FFmpeg e il client multimodale llama.cpp. AppKit gestisce inizializzazione, dischi, file, microfono e finestre. Lo schema privato `photomind://app` serve solo risorse del bundle e anteprime autorizzate. Le azioni della pagina attraversano un canale WebKit limitato al documento principale e pipe private. Il worker invoca le rotte ASGI in memoria con `httpx.ASGITransport`. Non avvia uvicorn o un listener TCP. Qwen è un processo locale a vita breve. Alla chiusura dell’app termina il gruppo del worker.

`Mac-Standalone/Engine/native_store.py` verifica il volume tramite UUID, punto di mount e filesystem. I percorsi interni sul volume Data di APFS e i dischi esterni seguono controlli distinti. La configurazione è scritta atomicamente dopo la preparazione. Le sorgenti dello Studio e la logica di ricerca sono condivise con la versione web descritta nei capitoli storici successivi.

## Flusso

```text
Cartella scelta dall’utente (sola lettura)
  → lettura bytes + SHA-256 + controllo stat
  → orientamento EXIF + RGB
  → SigLIP 2 FixRes 224 su Apple MPS
  → vettore normalizzato float32 (768 dimensioni)
  → SQLite sul P3 + anteprima JPEG sul P3

Query italiana → minuscole + tokenizer 64 token → encoder testuale
  → coseno con gli embedding salvati → risultati ordinati

Foto simile → embedding già salvato → stesso confronto vettoriale
```

## Componenti

| Modulo | Responsabilità |
| --- | --- |
| `storage.py` | Identità del volume, guardie, percorsi e variabili di ambiente |
| `engine.py` | Download esplicito, integrità, caricamento locale e inferenza MPS |
| `catalog.py` | Lettura immagini, impronte, indicizzazione incrementale, SQLite e ranking |
| `server.py` | API loopback, protezione delle richieste, operazioni e stato avanzamento |
| `cli.py` | Configurazione, diagnostica, installazione modello, ricerca e servizio |
| `launcher.py` | Avvio dal bundle, riutilizzo del servizio locale e apertura browser |
| `web/` | Interfaccia italiana, senza servizi, CDN o pacchetti JavaScript esterni |

## Modello fissato

`google/siglip2-base-patch16-224`, revisione `75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2`. Pesi safetensors, circa 1,50 GB; con tokenizer e configurazioni circa 1,54 GB decimali. Il modello è un encoder immagine/testo, non un LLM generativo. La variante FixRes è caricata dalle classi compatibili SigLIP di Transformers.

PyTorch 2.10.0, Transformers 4.57.6, Python 3.13 arm64. Inferenza float32, `eval()` e `inference_mode`, attenzione SDPA, dispositivo MPS obbligatorio. Preprocessing lento/PIL fissato con `use_fast=False`; query minuscole, padding e troncamento a 64 token. I vettori vengono normalizzati prima di memorizzarli o confrontarli.

La dimensione di ingresso fissa può penalizzare panoramiche molto larghe o dettagli piccoli. Le panoramiche del campione sono utili proprio per misurare questo limite; un confronto con NaFlex/risoluzioni superiori richiede un indice separato, non una sostituzione silenziosa.

## Storage vincolato

Il solo percorso passato dall’utente non basta. `diskutil info -plist` deve confermare UUID, volume esterno, mount, APFS e scrivibilità. `os.path.ismount` e il device vengono controllati prima di usare i dati. Le directory gestite non possono attraversare link simbolici o altri volumi. La localizzazione cerca prima il mount noto e poi gli altri mount per lo stesso UUID.

I controlli si ripetono all’avvio, prima delle operazioni AI, all’apertura del database e prima di scrivere anteprime/rapporti. Non esiste un percorso alternativo interno.

Dalla 0.4.1 la parte costosa, `diskutil info` (circa 150 ms), viene ripetuta al massimo ogni 3 secondi (`IDENTITY_TTL`) finché il volume conserva lo stesso `st_dev`. Ogni guardia controlla comunque montaggio, numero di dispositivo, rifiuto del disco interno, link simbolici e spazio libero. Uno smontaggio azzera la prova e un rimontaggio cambia il dispositivo, quindi forza subito la verifica completa. La stessa regola vale per `NativeStorage` dell’app Mac. Non viene smontato né riformattato alcun disco.

Prima degli import AI vengono impostati: `HF_HOME`, `HF_HUB_CACHE`, `HUGGINGFACE_HUB_CACHE`, `HF_ASSETS_CACHE`, `HF_XET_CACHE`, `TORCH_HOME`, `TORCHINDUCTOR_CACHE_DIR`, `TRITON_CACHE_DIR`, `XDG_CACHE_HOME`, `MLX_CACHE_DIR`, `OLLAMA_MODELS`, `TMPDIR/TMP/TEMP`, `PIP_CACHE_DIR`. Gli ultimi due runtime VLM sono soltanto predisposti, non installati. Gli override legacy Transformers ereditati vengono rimossi. Tutti questi percorsi sono sul P3.

Durante l’uso normale: `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, telemetria disabilitata. `from_pretrained` riceve soltanto il percorso locale e `local_files_only=True`; `trust_remote_code=False`. Il download è un sottocomando distinto, con revisione fissata e manifest SHA-256. Xet è disabilitato; la sua directory cache è comunque impostata sul P3.

Non è una garanzia contro il guasto fisico del disco o un’espulsione forzata nel preciso istante di una scrittura. Il programma fallisce senza ripiego e usa transazioni SQLite; un guasto può richiedere ripetizione del download o ricostruzione dell’indice. Non sono stati provocati guasti sul disco reale dell’utente.

## SQLite e persistenza

`meta(key,value)` conserva `model_key`: ID modello, revisione e versione di preprocessing. `photos` contiene `id`, percorso univoco, root sorgente, SHA-256, byte, mtime nanosecondi, larghezza/altezza, vettore BLOB little-endian float32, nome anteprima e data indicizzazione.

`model_key` deve corrispondere: un cambiamento incompatibile viene rifiutato, non produce un indice misto. Ogni foto usa una transazione. Connessioni chiuse esplicitamente; journal SQLite DELETE, timeout 30 secondi. Anteprime scritte su file temporaneo e sostituite atomicamente. Nessun pruning automatico in scansioni parziali.

Una foto può essere rielaborata se il contenuto cambia, l’anteprima manca o la colonna `pipeline` indica la vecchia lettura senza conversione colore di un originale con profilo diverso da sRGB. Dalla 0.4.1, se un percorso nuovo ha lo stesso SHA-256 di una voce il cui file non esiste più, la voce viene ricollegata al nuovo percorso e conserva il proprio `id`. Copie identiche ancora presenti restano voci distinte.

`candidates()` ordina le foto nuove, poi quelle con dimensione o data cambiate, infine le altre: ripetendo l’operazione si attraversa una cartella più grande del limite. `Catalog.prune()` cancella soltanto le voci il cui file manca mentre la cartella sorgente è raggiungibile, quindi un disco fotografico scollegato non svuota il catalogo. Conserva le foto usate nei progetti Studio e rimuove anteprime orfane. La pulizia dello Studio elimina allegati non referenziati ed esportazioni con più di un giorno.

La lettura delle immagini è centralizzata in `photomind/imaging.py`: codec HEIF registrati una volta per processo, conversione percettiva in sRGB dei profili ICC diversi e un solo elenco di errori di decodifica (`IMAGE_ERRORS`, che comprende `DecompressionBombError`).

Il ranking è una ricerca esatta con NumPy sull’intera matrice dell’indice corrente. La matrice resta in memoria finché data o dimensione del file SQLite non cambiano; l’esistenza degli originali viene invece controllata a ogni richiesta. È semplice, riproducibile e adatto al campione; una crescita a decine di migliaia di foto richiederà paginazione, letture selettive e un indice ANN o pgvector dopo misurazioni.

## API locale

| Metodo e percorso | Funzione |
| --- | --- |
| GET `/api/status` | Stato storage, conteggio, lavoro in corso, token della sessione |
| GET `/api/photos` | Galleria delle sorgenti ancora presenti |
| GET `/api/thumbnail/{id}` | Anteprima autorizzata tramite ID del database |
| GET `/api/search?q=...&limit=24` | Ricerca testo; query non vuota, massimo 500 caratteri |
| GET `/api/similar/{id}` | Foto simili, esclusa la foto di partenza |
| POST `/api/index` | JSON `folder`, `limit` tra 1 e 200; lavoro in background |
| POST `/api/shutdown` | Chiusura quando non ci sono operazioni AI in corso |

Le POST richiedono `X-PhotoMind-Token`. Host consentiti soltanto `127.0.0.1` e `localhost`, verifica Origin, nessuna abilitazione CORS, CSP same-origin, frame embedding negato, `nosniff`, cache HTTP disabilitata. Il token è una protezione contro richieste web esterne, non un sistema multiutente. Il binding resta `127.0.0.1`.

La mutua esclusione delle operazioni AI è in-process. SQLite protegge le transazioni, ma la release non offre orchestrazione di più worker: usare una sola indicizzazione alla volta, evitando un comando CLI simultaneo al servizio. Per LAN/Proxmox serviranno autenticazione e controlli aggiuntivi.

## Decisioni adottate

- **Solo Mac nel primo MVP:** riduce le variabili da verificare prima di usare infrastrutture distribuite.
- **P3 identificato per UUID:** il nome del mount può cambiare e non è una prova d’identità.
- **SQLite + confronto esatto:** evita servizi aggiuntivi per 25–200 foto; facilita backup e riproduzione.
- **Nessun VLM adesso:** prima verificare pertinenza, costo e limiti della ricerca vettoriale.
- **Nessuna percentuale di “correttezza”:** il coseno serve all’ordinamento, non alla certificazione semantica.
- **Bundle launcher leggero:** avvio dal Finder con icona reale; Python e sorgenti restano separati e modificabili.
- **Lock delle versioni:** stabilizza preprocessing e comportamento delle librerie.

## Filtro della ricerca testuale

Il profilo `relevance` è condiviso da interfaccia, API e CLI. Dopo aver escluso gli originali irreperibili e calcolato i coseni, il catalogo conserva i punteggi grezzi maggiori o uguali a `max(minimo, frazione × miglior coseno)` e applica il limite di risultati. Le coppie minimo/frazione sono 0,055/0,60 per Ampia, 0,075/0,75 per Bilanciata e 0,085/0,90 per Stretta. Sono valori empirici specifici del checkpoint attuale. La ricerca foto-foto usa una distribuzione diversa e mantiene il ranking visivo precedente.

## Studio 0.2

`studio_state.py` conserva su P3 `data/studio.sqlite3`. La tabella projects registra JSON validato, revisione e data. Una UPDATE condizionata alla revisione previene la perdita di modifiche concorrenti. La tabella cache lega descrittori derivati a identificatore foto, algoritmo e SHA-256. I lettori riusano una connessione durante la scansione. Prima delle scritture si riverifica il volume.

`studio_vision.py` calcola SigLIP su riquadri sovrapposti, istogrammi locali dei bordi e una griglia di luminanza. La ricerca di originali usa SIFT, rapporto tra i due vicini e omografia RANSAC con controlli su inlier, copertura e poligono. Se il secondo candidato è vicino al primo lo stato è ambiguo. Per il ritorno sul posto l’inversa dell’omografia riporta B nello spazio di A. `studio_api.py` gestisce anche la fusione per rango tra due esempi e testo nella riscoperta.

`chroma.py` raccoglie i colori delle anteprime (lato massimo 180), raggruppando le celle RGB a 4 bit per canale. Calcola distanze CIE76 in CIELAB con raggio 24. La copertura somma i pesi delle celle ammesse. Il punteggio include anche distanza e proporzioni della palette. I preset accettano toni alternativi all’interno di ogni famiglia. Una famiglia rappresentata deve occupare almeno l’1%. Scala, quantizzazione e versione dell’algoritmo determinano la chiave cache. I file con un profilo ICC diverso dal consueto sRGB vengono convertiti con LittleCMS quando il profilo è leggibile. I file privi di profilo o con profilo illeggibile usano l’anteprima interpretata come sRGB. La mappa visiva usa una risoluzione più alta, quindi i bordi possono differire leggermente dalla misura aggregata.

`studio_exports.py` prepara i PDF e le sequenze FCPXML. La prova A4 usa l’originale orientato e una scala di 300 dpi. I media editoriali, i WAV e le esportazioni restano sotto `studio/` sul P3. Le richieste di modifica o di esportazione che crea file richiedono il token locale. `web/studio*.js` implementa i pannelli interattivi in moduli nativi senza servizi esterni.

La scansione dei descrittori è lineare nel numero di fotografie disponibili. Le stime di latenza del campione non sono una previsione per un NAS o un archivio di migliaia di RAW.

## Ricerca unificata 0.3

`search_intent.py` interpreta regole italiane esplicite, conserva le parole del soggetto e consente di forzare il metodo. In automatico «mare» interroga la scena mentre «colori del mare» richiama la palette. Le frasi non riconosciute passano a SigLIP come scene. Il confronto dei dettagli riusa i descrittori `regions-v1`. I toni freddi e caldi riusano gli istogrammi sRGB. Per le temperature il criterio operativo è HSV con saturazione ≥ 0,12 e differenza tra componente RGB massima e minima ≥ 0,06 su scala unitaria. I toni freddi occupano 155–275 gradi e i caldi 335–360 o 0–65. Questo misura tinte, anche in una scena a luce mista. La percezione fotografica della temperatura può differire. Per una richiesta mista ogni candidato supera entrambi i filtri. L’ordinamento somma le posizioni nelle due classifiche, con precedenza della scena a parità.

`GET /api/studio/search` accetta q, mode, relevance e limit. `POST /api/studio/search/review` accetta query, mode, photo, signature e decision (keep/hide/clear) con token locale. Il database Studio registra il giudizio per parole normalizzate, intento risolto, ID foto e SHA-256. Si applicano i giudizi prima del limite di visualizzazione. Una conferma esplicita può recuperare uno scatto sotto soglia, senza attribuirgli un punteggio inventato. L’API storica `/api/search` e la CLI continuano a fornire il confronto globale usato da altri strumenti.

## Revisione 0.4.1

L’indicizzazione dal server o dall’app termina con la **Preparazione Studio**: date di scatto, punti SIFT, istogrammi cromatici e vettori regionali vengono calcolati mentre il lock dell’operazione è ancora attivo. Le cache derivate dalle anteprime usano come firma SHA-256 più data di indicizzazione, quindi si rinnovano quando un’anteprima viene rigenerata.

Il motore dell’app Mac legge stdin in un thread dedicato e crea un task per ogni richiesta. Le risposte di Qwen, la preparazione dei modelli e l’attivazione girano in thread separati. Preparazione e Qwen hanno ciascuno un lock: una seconda richiesta dello stesso tipo viene rifiutata con un messaggio. Le richieste all’API passano dal trasporto ASGI di httpx e quindi dal threadpool di Starlette, come con uvicorn.

Lo Studio annuncia le modifiche non salvate con l’evento `photomind:dirty`. La finestra nativa chiede conferma per ogni navigazione del frame principale che lascia la pagina, compresi swipe e ricaricamento. Se il processo Python termina, `Engine.disconnected` riporta la finestra alla configurazione con il pulsante **Riavvia il motore**.
