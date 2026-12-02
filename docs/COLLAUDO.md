# Collaudo e misurazioni — 2 dicembre 2026

## Esito e perimetro

Il MVP locale è funzionante sul Mac dell’utente. Il collaudo ha coperto installazione, storage vincolato, inferenza MPS, 25 JPEG scelti dall’utente, ricerca italiana, simili, persistenza, interfaccia desktop/layout stretto e conservazione degli originali. La validazione editoriale della qualità da parte dell’utente e l’estensione a un archivio grande restano fasi successive.

## Ambiente effettivamente verificato

| Voce | Riscontro |
| --- | --- |
| Mac | Apple M1 Max, 32 GiB memoria unificata |
| Sistema | macOS 27.2.1, arm64 |
| Python | 3.13.18 arm64, ambiente virtuale isolato |
| PyTorch | 2.10.0, MPS compilato e disponibile; inferenza reale eseguita |
| P3 | Mount reale `/Volumes/P3 Plus 4TB`, volume esterno APFS scrivibile |
| Spazio iniziale | Circa 953 GB decimali liberi (888 GiB) |
| Modello | SigLIP 2 Base FixRes 224, revisione fissata in configurazione |
| Campione | 25 JPEG, 95.293.159 byte, selezionati dall’utente |
| Database | SQLite persistente sul P3 |

L’UUID completo e lo snapshot locale sono conservati in `docs/private/`. Non è stata modificata la configurazione di altri dischi, di Synology o di Proxmox.

## Prestazioni reali

| Misura | Risultato |
| --- | --- |
| Caricamento modello, processo benchmark | 2,81 s |
| Prima indicizzazione di 25 immagini | **29,07 s**, escluse le 2,81 s di caricamento modello |
| Immagini nuove / errori | **25 / 0** |
| Velocità media primo passaggio | 0,86 immagini/s, I/O e guardie storage compresi |
| Tempo mediano per immagine | 0,86 s |
| P95 per immagine | 1,20 s |
| Secondo passaggio | **10,45 s**, 25 riconosciute, 0 embedding ricalcolati |
| Ricerche testuali, 8 query dopo caricamento | **0,366 s mediana**, da 0,340 a 0,722 s |
| Picco RSS del processo benchmark | **2.019 MiB**, circa 1,97 GiB |
| Memoria GPU allocata riportata da MPS | 1.431 MiB |

RSS e memoria GPU non vanno sommati come se fossero due banchi separati: il Mac usa memoria unificata e le metriche hanno significati differenti. I risultati sono un singolo collaudo su questo campione, non una media statistica su molte sessioni. Non includono una lettura dal NAS. Le foto comprendono panoramiche da 6000×2216 e immagini più grandi; il campione non è rappresentativo di ogni archivio.

Il secondo passaggio conserva lettura, hashing e decodifica ma salta l’encoder. Una nuova prova dall’interfaccia ha riconosciuto tutte le 25 foto in 10,59 s, senza errori.

## Qualità semantica diagnostica

Dopo ispezione visiva del campione sono state scelte sette query con una foto attesa: negozio di artigianato, bambina con luci al pianoforte, musicista con chitarra, scala mobile, ritratto, persona che corre sulla spiaggia, persona dietro una grata. In tutti e sette i casi la prima immagine è risultata quella attesa; per la grata erano accettabili due scatti della sequenza.

Questo è un controllo mirato e non indipendente: **non equivale a un’accuratezza del 100% sull’archivio**. Le query sono state scelte conoscendo le foto. Le ricerche più generiche e quelle con oggetti assenti restituiscono comunque un ordinamento; non c’è un classificatore di assenza. “Fotografia in bianco e nero”, per esempio, non garantisce che ogni risultato sia realmente monocromatico.

La ricerca visiva della foto con grata ha restituito per prima la foto vicina della stessa scena, escludendo correttamente la foto di partenza.

## Integrità degli originali

Per tutti i 25 file sono stati confrontati SHA-256, dimensioni e `mtime_ns` prima e dopo la prima indicizzazione, il passaggio ripetuto e le query del benchmark: **identici**. Il codice apre i sorgenti in sola lettura. Non sono stati scritti EXIF/XMP, modificati file o cataloghi Lightroom, né aperte librerie Foto per modificarle.

I manifest completi sono sul P3 in `PhotoMind/benchmarks/originals-before.json` e `originals-after.json`, con copie locali nelle evidenze private.

## Storage, modello e offline

- Il mount è stato rilevato, non supposto; UUID, natura esterna, APFS, scrivibilità e spazio verificati.
- Pesi e tokenizer installati soltanto sotto `PhotoMind/models/` sul P3; circa 1,54 GB decimali in tutto.
- Cache/temporanei configurati prima degli import AI; nessun fallback interno previsto.
- Verifica SHA-256 completa dei file scaricati eseguita.
- Caricamento e ricerca ripetuti in un processo con i socket Python bloccati: **zero tentativi di connessione** e risultati disponibili. Non è stato spento il Wi-Fi del Mac né applicato un firewall al sistema.
- Assenza del volume, UUID errato, volume interno e symlink sono coperti da test controllati. Non è stato espulso forzatamente il P3 reale durante una scrittura.

## Suite e installazione

**11 test automatici superati**, includendo controlli storage, integrità, incremento, persistenza, immagini corrotte, orientamento, mismatch modello e API/origini/token. Encoder sintetico nei test unitari; le misure precedenti usano SigLIP reale.

`pip check`: nessuna dipendenza incompatibile. Controlli sintattici JavaScript e shell superati. Resta un avviso di deprecazione del test client Starlette/httpx, senza fallimenti.

Lo script `setup.sh` è stato eseguito in una copia pulita, ricreando da zero l’ambiente virtuale e reinstallando tutte le versioni fissate. Diagnostica MPS e test superati. I pacchetti erano disponibili nella cache sul P3; nessun modello è stato scaricato sul disco interno. Non è stato reinstallato il sistema operativo né Homebrew.

## Interfaccia e bundle

Verificati nel browser: galleria da 25 immagini, ricerca italiana, apertura anteprima, foto simili, modulo cartella, reindicizzazione, conteggi e messaggi. Controllo visivo a 1440×1080 e 390×844; nessun errore nella console della pagina PhotoMind durante le prove. Il layout stretto è una verifica visuale: l’app resta accessibile solo dal Mac, non dall’iPhone in LAN.

Il bundle incorpora un’icona `.icns` dedicata con risoluzioni macOS. Avvio dal Finder, arresto del servizio e recupero dell’indice dopo riavvio sono verificati. La porta 8787 è stata scelta perché 8765 era già occupata da un’altra app, lasciata invariata.

## Limiti non coperti

Nessun test di archivio completo, NAS, multiutente, Proxmox, VLM, guasto fisico del P3 o decine di migliaia di immagini. RAW esclusi. HEIC/TIFF/PNG/WebP hanno decoder disponibili ma non un campione reale validato in questa sessione. Mancano cancellazione dall’indice, rinomina automatica, paginazione, lock tra processi e valutazione umana indipendente della pertinenza. Il bundle è un launcher locale, non un’app universale autonoma.

## Evidenze conservate

`docs/private/reports/` conserva JSON e log pertinenti; `docs/private/screenshots/` conserva schermate e icona estratta dal bundle. La fonte principale operativa resta `PhotoMind/benchmarks/` e `PhotoMind/logs/` sul P3. I numeri di questo documento provengono dal primo rapporto, conservato senza sovrascriverlo con le ripetizioni.

## Verifica successiva alla consegna del MVP · filtro di pertinenza

Sul medesimo indice di 25 JPEG, la query “occhi” mostrava 24 risultati nell’interfaccia originale. Dopo la correzione, Bilanciata restituisce soltanto il ritratto (0,08683). Il candidato successivo aveva coseno 0,06012. Ampia restituisce quattro foto e Stretta una. “Una persona dietro una grata metallica” restituisce i due scatti della sequenza, “spiaggia” undici, “un orso polare nella neve” zero. “Una bicicletta” mantiene un candidato a 0,08814 che richiede verifica visiva. Il filtro riduce la coda e può perdere corrispondenze deboli.

Verificati galleria da 25 immagini, ricerca per somiglianza tra le due foto della grata, cambio profilo e messaggio specifico per zero corrispondenze. I punteggi per file sono registrati in `docs/private/reports/soglia-mondello.json`. La suite aggiornata comprende 12 test.

## Studio 0.2 con affinità cromatiche · 2 dicembre 2026

Il collaudo ha usato il medesimo campione di 25 JPEG, un indice di prova separato per i progetti editoriali e il modello già sul P3. Sono passati **21 test automatici**. Le prove sintetiche coprono fra l’altro conflitti di salvataggio, esclusioni, date e servizi diversi, riquadri, casi ambigui e vuoti, profili colore, DNG, PDF e XML. Il test client della dipendenza Starlette emette un avviso di deprecazione.

| Prova sul campione | Esito |
| --- | --- |
| Dettaglio «occhi», Bilanciata | 2 foto, punteggi 0,12199 e 0,10644. Le regioni migliori occupano il 36% della larghezza e altezza dei rispettivi scatti. |
| Preparazione regionale e ricerca | 51,38 s al primo passaggio di sviluppo. Nella versione ottimizzata la query a indice pronto ha richiesto 0,94 s. |
| Originali di 20 ritagli noti | 20 primi candidati corretti, inclusi i due scatti ravvicinati della grata. Tutti i derivati sono ridotti e ricompressi, metà monocromatici, ogni terzo ruotato. Mediana 0,91 s con descrittori già disponibili. |
| Controlli di astensione | Immagine uniforme e rumore artificiale hanno dato zero candidati. Due duplicati del test sintetico hanno prodotto «ambiguo». |
| «Arancio» con superficie minima 2%, 10%, 30% | Rispettivamente 3, 2 e 1 foto. Il primo candidato ha circa il 32% della superficie compatibile. |
| «Colori del tramonto», 10% | 3 candidati. Una ricerca calda ha richiesto 0,69 s nella prova cromatica. Il primo passaggio cromatico per «arancio» ha richiesto 13,57 s, inclusa la creazione dell’indice. |
| Integrità | SHA-256, byte e data di modifica di tutti i 25 originali identici al manifest iniziale. |
| Ingombro sul P3 | Sul campione, circa 1,90 MB di descrittori regionali e 4,37 MB geometrici compressi, esclusa la struttura SQLite. |

La prova browser in Chrome ha attraversato i sette strumenti e la ricerca cromatica, con microfono simulato, caricamento di uno sfondo, parete di tre stampe, selezione di un dettaglio, confronto, salvataggio, riapertura, maschera cromatica ed esportazioni. Verificate anche l’assenza di errori JavaScript e la larghezza di 390 pixel. Il PDF di prova contiene una pagina A4 da 595,2 × 841,92 punti. Il file FCPXML 1.10 esportato è valido secondo la DTD di Final Cut Pro presente sul Mac. I tre JPEG e il WAV referenziati esistono. L’installazione con ambiente Python ricreato da zero e il bundle con icona sono stati verificati sullo stesso Mac.

Il campione contiene JPEG ed esportazioni, con 20 file senza profilo incorporato e 5 con profilo sRGB. Un DNG sintetico è stato decodificato in RGB e un TIFF di prova con profilo LAB è stato convertito in sRGB. Per attestare la compatibilità di modelli specifici di fotocamera servono i relativi RAW reali. L’allineamento e la sagoma sono stati verificati su due riprese disponibili. Restano da provare un ritorno sul posto in anni diversi, una fotografia di stampa dietro vetro, la stampa fisica al 100%, l’importazione in una libreria Final Cut di lavoro e la creazione della raccolta in un catalogo Lightroom di prova. Le preferenze editoriali e cromatiche personali richiedono la valutazione del fotografo.

I rapporti macchina e le schermate dimostrative sono in `docs/private/`. Gli script per ripetere il collaudo sono indicati in [Sviluppo](SVILUPPO.md).

## Usabilità dell’interfaccia Studio · 2 dicembre 2026

Nel browser Chrome sono stati percorsi gli otto strumenti con la galleria Mondello e progetti di prova separati. Le prove hanno incluso salvataggio e riapertura, scelta visiva di A/B, ricerca per nome nel selettore, apertura delle immagini con Invio e ritorno al comando iniziale con Esc, ritaglio da tastiera, segnalazione dei riferimenti sulla sagoma, parete ingrandita e controllo della sequenza esportata.

Sulla stessa fotografia, alla stessa dimensione della finestra di 2112 × 1080 pixel CSS, il confronto affiancato è passato da circa 241 × 160 a 1039 × 690 pixel effettivi di immagine. L’area di lavoro dello Studio passa da 1460 a 2112 pixel di larghezza. Sui lati rimane un piccolo bordo di 14 pixel. Le proporzioni dello scatto determinano l’area realmente occupata.

Controllati Studio e Galleria a 320, 390, 640, 768, 1024, 1536 e 2112 pixel di larghezza. Nessuna delle otto schede ha richiesto scorrimento orizzontale. Provati anche ingrandimento della pagina al 200% tramite CSS, emulazione touch, albero di accessibilità della guida Parete e percorso da archivio vuoto all’apertura dell’indicizzazione. Superati i 21 test Python e il percorso browser di regressione. Queste prove tecniche non comprendono sessioni osservate con utenti o una certificazione di accessibilità.

## Ricerca unificata 0.3 · Mondello

Chrome ha eseguito le ricerche dalla galleria con il profilo Bilanciata su 25 JPEG, con cache regionali e cromatiche già preparate. Il servizio di prova ha usato il modello sul P3 e un database Studio separato. Le durate seguenti appartengono a una singola esecuzione e includono l’elaborazione lato servizio.

| Ricerca | Foto mostrate | Tempo | Riscontro |
| --- | ---: | ---: | --- |
| colori freddi | 19 | 1,25 s | Il primo scatto ha il 76,1% della superficie nei toni freddi. Tutti i risultati raggiungono il 30%. |
| colori caldi | 4 | 0,76 s | Prima la foto della bottega, con il 99,0% di superficie calda. |
| spiaggia | 11 | 11,63 s | Prima ricerca semantica del processo, incluso il caricamento del modello. |
| spiaggia dai toni freddi | 10 | 1,19 s | Il primo scatto ha il 73,0% di superficie fredda e supera la selezione semantica. |
| occhi | 2 | 0,98 s | Il ritratto frontale e la foto al pianoforte. Nel primo si vedono entrambi gli occhi, nel secondo un occhio di profilo. Ritagli apribili in galleria. |

Verificati da browser anche l’esclusione di un risultato, la persistenza alla ricarica, il recupero dal selettore fotografico, l’annullamento, il cambio di metodo, la superficie in Stretta e la mappa dello Studio alla stessa soglia. Controllato il layout a 390 px e l’assenza di errori JavaScript durante il percorso. La suite contiene 39 casi passati con dati di prova, compresi rifiuto di un giudizio obsoleto e invalidazione dopo la reindicizzazione di un file cambiato. Impronte SHA-256, dimensioni e date dei 25 originali corrispondono al manifest iniziale. I giudizi del collaudo non sono stati inseriti nel catalogo personale.

Anche il percorso di regressione browser dei sette strumenti e della ricerca cromatica dello Studio è passato con salvataggio, riapertura, allegati e schermo stretto.

Il campione contiene molte panoramiche della stessa spiaggia. Conteggi e percentuali di superficie non stimano l’accuratezza su un archivio diverso. Il giudizio del fotografo resta necessario per stabilire se «occhi» significa occhi visibili o sguardo protagonista.

## 0.4.0 · App Mac autonoma e primo avvio

**Ambiente.** Mac Studio M1 Max con 32 GiB e macOS 27.2.1. Il sistema ha identificato il P3 come volume APFS esterno scrivibile e il disco interno come volume dati APFS. È stata provata la selezione di una cartella interna fino all’anteprima del piano. I download e l’inferenza reale sono stati effettuati solo sul P3.

**Inizializzazione.** Il profilo di prova nuovo apre la schermata senza edizione o cartella preselezionata e con il pulsante di preparazione disabilitato. La prova ha selezionato il disco del catalogo, poi Base e, separatamente, Plus. Sono stati riusati i pesi di SigLIP già presenti. L’acquisizione reale di Qwen sul P3 ha scaricato 5.027.784.800 byte di modello e 752.289.728 byte di proiettore visivo. Entrambi hanno superato la verifica SHA-256. Chiudendo e riaprendo il motore con il profilo temporaneo si ritrova l’edizione Plus. Le preferenze personali sono riservate alla scelta del proprietario.

**Eseguibile e installer.** Il bundle arm64 porta il proprio interprete. L’audit ha ispezionato 193 binari Mach-O e non ha rilevato dipendenze assolute da Homebrew o dalla cartella di build, collegamenti esterni o pesi GGUF/safetensors incorporati. La firma ad hoc ha superato la verifica approfondita. Il DMG ha superato la verifica del checksum, il montaggio in sola lettura e la verifica della firma dell’app montata. Il motore avviato direttamente dall’immagine ha riconosciuto il primo avvio con profilo vuoto. La distribuzione pubblica notarizzata e la prova su un secondo Mac rimangono da eseguire.

**Finestra e catalogo.** Percorso AppKit/WebKit con profili separati per Base e Plus, caricamento delle 25 miniature, ricerca «occhi», apertura foto, recupero della risposta Plus nella finestra e ricerca cromatica nello Studio. Il test esegue le stesse classi native del bundle e simula la selezione della destinazione senza interagire con le preferenze personali. Il pannello microfono con input fisico e tutte le singole esportazioni non sono stati ripercorsi nella versione desktop. Le prove precedenti dello Studio rimangono documentate sopra. Le suite Python totalizzano 42 casi superati, compresi rifiuto di un volume assente e gestione di download incompleti con dati sintetici.

### Verifica visiva delle risposte di Qwen

| File nella cartella di prova | Cosa si vede nella foto | Risposta effettiva nella prova | Secondi |
|---|---|---|---:|
| `_DSF8429-Modifica.jpg` | Ritratto frontale, entrambi gli occhi distinguibili | «Due occhi della persona ritratta sono visibili.» | 8,95 |
| `_DSC6977-Modifica.jpg` | Pianoforte, volto di profilo. Un solo occhio è chiaramente distinguibile anche ingrandendo l’originale. | «Due occhi.» La risposta sovrastima il dettaglio visibile. | 9,13 |
| `_R005416.JPG` | Veduta sul mare di Mondello, nessun occhio distinguibile | «No, non si vedono gli occhi di una persona.» | 6,25 |

Nel medesimo passaggio il motore integrato ha restituito 19 foto per «colori freddi» in 0,88 s e due per «occhi» in 6,46 s. Tempi singoli su questo Mac. Il reperimento delle due foto e la conta richiesta al VLM sono prove diverse. Il nome della cartella non descrive ogni suo scatto. I rapporti con i nomi delle foto e le schermate dell’app sono conservati in `docs/private/`.

## 0.4.1 · Revisione del codice · 2 dicembre 2026

Prove eseguite da Claude Opus 5.5 sul Mac Studio M1 Max con il P3 collegato.

| Verifica | Prima | Dopo |
| --- | --- | --- |
| Una guardia dello storage sul P3 | 0,147 s ogni chiamata | 0,147 s al massimo ogni 3 s, poi controlli locali |
| Secondo passaggio, 25 foto Mondello | 10,45 s | **1,99 s**, mediana 0,046 s per foto, 25 invariate, 0 errori |
| Ricerca «occhi» a cache calda | 0,98 s | **0,035 s** |
| Ricerca «mare» a modello caricato | non misurata | 0,018 s |

La prima ricerca per dettaglio dopo l’aggiornamento ricalcola una volta le regioni (8,8 s su 25 foto), perché la cache segue ora la data dell’anteprima. Le indicizzazioni successive le precalcolano. I vettori regionali ricalcolati coincidono con quelli in cache sulle 25 foto del campione.

**Collaudi browser.** `check_gallery_search.cjs` sul campione Mondello: «colori freddi» 19, «colori caldi» 4, «spiaggia» 11, «spiaggia dai toni freddi» 10, «occhi» 2. `check_studio_ui.cjs`: sette strumenti, ricerca cromatica, allegati, salvataggio, riapertura e schermo stretto superati. Il catalogo personale contiene ora 39 foto (14 TIFF aggiunti dopo il collaudo 0.3). Per questo il server di prova accetta `--source` e limita la vista al campione Mondello senza modificare il catalogo.

**Suite.** 52 test web e 5 test del motore Mac superati. Nuovi casi: immagine oltre il limite di Pillow, data di scatto della stessa immagine, HEIC in un processo nuovo, conversione Adobe RGB → sRGB, ricalcolo unico delle righe ad ampio gamut, cartella più grande del limite, foto rinominata, pulizia con disco scollegato e foto di progetto, pulizia degli allegati, preparazione Studio, cache della matrice, cache della verifica UUID, configurazione atomica, risposte parallele del motore e riga non valida.

**App Mac 0.4.1.** Build con l’ambiente `.venv`, identico a `requirements.lock`, in 69 s. L’audit ha ispezionato 193 binari Mach-O senza problemi e la firma ad hoc supera `codesign --verify --deep --strict`. `check_bundle.py` con l’interprete incluso e il P3: primo avvio vuoto, piano locale, preparazione Base e Plus senza download, Qwen rifiutato in Base, «colori freddi» 20 risultati in 0,011 s, «occhi» 5 risultati sul catalogo da 39 foto. Risposte di Qwen: ritratto «Due occhi della persona ritratta sono visibili.» in 20,5 s, pianoforte «Due occhi.» in 8,6 s (errore già noto: se ne distingue uno), paesaggio «No, non si vedono gli occhi di una persona.» in 5,5 s. `run_window_check.py --tier plus`: procedura di primo avvio, galleria, ricerca «occhi», anteprima, risposta di Qwen nella finestra e Studio superati. Il DMG da 260 MB supera `hdiutil verify`, si monta in sola lettura e l’app montata supera la verifica della firma. Restano da provare a mano lo swipe con modifiche non salvate e il riavvio del motore dopo un’interruzione.

**Catalogo personale.** All’apertura il catalogo sul P3 riceve una colonna `pipeline` e un indice sullo SHA-256. La modifica è additiva: la 0.4.0 continua a leggerlo.
