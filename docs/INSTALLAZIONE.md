# Installazione da zero

## Installare PhotoMind Studio 0.4 dal Finder

Scarica il DMG dalla [release Mac](https://github.com/giuseppelupo1979/PhotoMind/releases/tag/v0.4.1-macos), copia **PhotoMind Studio.app** e avviala. Scegli una cartella su disco interno o esterno, seleziona Base oppure Plus e conferma. La [guida al primo avvio](../Mac-Standalone/README.md) descrive spazio, passaggi, cambio disco, aggiornamento e recupero dei download. L’utente finale non deve installare Python, Homebrew o un servizio web. Per il catalogo Mondello seleziona la cartella **PhotoMind** sul P3.

Le sezioni Terminale che seguono documentano la precedente installazione web per sviluppo. Entrambe le versioni possono leggere lo stesso archivio. Per indicizzare e modificare progetti usa un’app alla volta.

## 1. Requisiti

- Mac Apple Silicon con esecuzione nativa arm64. Il MVP richiede MPS; non cambia automaticamente su CPU.
- macOS compatibile con PyTorch 2.10 (almeno macOS 14). Per una nuova installazione con Homebrew, seguire i requisiti correnti di Homebrew; il collaudo effettivo è su macOS 27.2.1.
- Python **3.13 arm64**. Non usare il Python 3.15 predefinito se presente: l’ambiente è fissato alla serie 3.13.
- Disco esterno APFS scrivibile, almeno **5 GiB liberi prima del download**. Il modello occupa circa 1,54 GB decimali, più librerie, cache e anteprime.
- Internet per installare i pacchetti e scaricare inizialmente SigLIP 2. L’uso successivo avviene offline.
- Una cartella di immagini scelta dall’utente. Nessun accesso automatico all’intero archivio.

Il codice e `.venv` possono stare sul disco interno. Pesi, cache AI, cache di installazione, temporanei applicativi, database, anteprime e rapporti operativi stanno sul disco esterno. Le cache e la memoria virtuale amministrate dal sistema operativo non sono directory di modelli gestite dall’app.

## 2. Preparare macOS

Aprire Terminale. Se mancano gli strumenti Apple per sviluppatori:

```bash
xcode-select --install
```

Attendere la fine dell’installazione. Se manca Homebrew, usare l’installer ufficiale di [brew.sh](https://brew.sh/), poi seguire le sue istruzioni per aggiungerlo al percorso del Terminale. Lo script PhotoMind non installa Homebrew tramite uno script remoto eseguito silenziosamente.

Con Homebrew disponibile, `setup.sh` installa automaticamente `python@3.13` se non trova Python 3.13. In alternativa installarlo prima:

```bash
brew install python@3.13
/opt/homebrew/bin/python3.13 --version
```

È possibile usare una distribuzione Python 3.13 arm64 ufficiale, purché `python3.13` sia raggiungibile nel PATH. `setup.sh` controlla versione e architettura.

## 3. Ottenere i sorgenti

Clona i sorgenti con `git clone https://github.com/giuseppelupo1979/PhotoMind.git` e passa nella cartella `PhotoMind`. Per l’app desktop segui prima la guida Mac. Le istruzioni successive ricostruiscono anche l’ambiente web di sviluppo.

Aprire un Terminale nella cartella che contiene `pyproject.toml`, `requirements.lock` e `scripts/`.

## 4. Identificare il disco reale

```bash
ls /Volumes
diskutil info "/Volumes/NOME EFFETTIVO DEL DISCO"
df -h "/Volumes/NOME EFFETTIVO DEL DISCO"
```

Non presumere `/Volumes/P3`. Sul Mac di collaudo il nome effettivo è **P3 Plus 4TB**. Il software registra l’UUID, controlla che il volume sia esterno, APFS, scrivibile e montato. Un disco diverso con lo stesso nome viene rifiutato. Se il nome cambia, PhotoMind cerca lo stesso UUID tra i volumi montati.

## 5. Installare con un comando

```bash
bash scripts/setup.sh --volume "/Volumes/NOME EFFETTIVO DEL DISCO" --download-model --with-voice
```

Lo script esegue, in ordine:

1. Verifica macOS arm64 e seleziona Python 3.13.
2. Registra o verifica la configurazione del volume, senza sovrascrivere una configurazione esistente con un altro disco.
3. Predispone tutte le directory gestite sul volume esterno e imposta i percorsi delle cache.
4. Crea `.venv` dentro il progetto.
5. Installa `requirements.lock` e il progetto in modalità modificabile; verifica le dipendenze con `pip check`.
6. Esegue `photomind doctor` per verificare MPS e percorsi.
7. Solo con `--download-model`, scarica la revisione fissata di SigLIP 2 e controlla i checksum.
8. Esegue i test e genera `PhotoMind AI.app`, con icona `.icns` incorporata.

Opzioni: `--no-app` evita la generazione del bundle; `--skip-tests` evita i test, utile solo per esigenze specifiche; `--help` mostra l’uso. Se la configurazione esiste, si può omettere `--volume` e lo script cerca l’UUID registrato.

Per installare il software senza scaricare il modello:

```bash
bash scripts/setup.sh --volume "/Volumes/NOME EFFETTIVO DEL DISCO"
```

Per scaricare in seguito:

```bash
.venv/bin/python -m photomind download
.venv/bin/python -m photomind verify-model
```

La galleria non effettua download impliciti. Se il modello non è disponibile, la ricerca restituisce un errore esplicito.

## 6. Primo avvio e primo campione

Aprire `PhotoMind AI.app` dalla cartella del progetto, oppure:

```bash
bash scripts/start.sh
```

L’app apre il browser sulla porta indicata in `config.local.json`, normalmente **8787**. Premere **Indicizza una cartella**, incollare il percorso delle fotografie e mantenere il limite iniziale di 50. Il servizio non è esposto in LAN.

Da Terminale:

```bash
.venv/bin/python -m photomind index "/percorso/del/campione" --limit 50
.venv/bin/python -m photomind search "persone sulla spiaggia"
```

Per una verifica ripetibile del campione, con lettura delle impronte prima/dopo:

```bash
.venv/bin/python scripts/benchmark_sample.py "/percorso/del/campione" --limit 50
```

Questo script legge le impronte di tutti i file nella cartella scelta: usarlo su un piccolo campione dedicato, non alla radice di un archivio grande.

## 7. Configurazione persistente

`config.local.json` contiene UUID, ultimo mount noto, revisione del modello, dispositivo, porta e ultima cartella indicizzata. Non contiene credenziali. È escluso da Git.

Il percorso `PhotoMind/` viene ricostruito dal volume verificato; non è accettato un arbitrario percorso interno come cache. La porta si modifica nel campo `port`, con il servizio fermo. `serve --port NUMERO` permette un override per il solo avvio da Terminale.

## 8. Reinstallazione, altro Mac e cambio disco

**Stesso Mac, stesso disco:** chiudere il servizio, conservare `config.local.json`, rinominare `.venv` in `.venv.backup`, eseguire di nuovo `setup.sh`. Il database e i modelli restano sul P3. Eliminare l’ambiente precedente solo dopo verifica.

**Altro Mac Apple Silicon:** trasferire i sorgenti e collegare il disco originale. Ricreare `.venv` con lo script; un ambiente virtuale non va copiato tra Mac. I percorsi delle fotografie nel database sono assoluti: le foto su disco interno vanno reindicizzate dal nuovo percorso, oppure mantenute nella stessa struttura. Le vecchie righe non raggiungibili non vengono mostrate.

**Altro disco fisico:** non basta rinominare un volume in P3. Prima effettuare una copia verificata di `PhotoMind/` sul nuovo disco, con servizio fermo; conservare una copia della configurazione e creare esplicitamente una nuova configurazione per il nuovo UUID. Questa migrazione non è automatica e non va usata come fallback durante un errore.

**Sorgenti spostati in un’altra cartella:** ricreare `.venv` e il bundle; gli script di avvio cercano il progetto relativamente alla posizione dell’app. Il bundle deve restare dentro la cartella del progetto: non è un’app autonoma con Python incorporato.

## 9. Verifica e rimozione

```bash
.venv/bin/python -m photomind doctor
.venv/bin/python -m photomind verify-model
bash scripts/test.sh
```

Per disinstallare, fermare PhotoMind, archiviare sorgenti/configurazione/indice se utili e rimuovere soltanto le directory del progetto esplicitamente scelte. Non esiste uno script che cancelli automaticamente foto, modelli o database. La cartella degli originali non fa parte dell’installazione.

## 10. Cosa è stato davvero provato

Lo script è stato eseguito in una copia pulita, ricreando `.venv` e installando tutte le dipendenze da `requirements.lock`. Verifica dipendenze, controllo MPS e suite test sono passati. Il download iniziale e la verifica integrale dei pesi sono stati eseguiti separatamente sul P3. Non è stato reinstallato da zero l’intero sistema macOS o Homebrew del Mac dell’utente.

## Aggiornare un’installazione già indicizzata al filtro di pertinenza

Chiudere il servizio con **Chiudi PhotoMind**, aggiornare i sorgenti e riaprire l’app dal Finder. Il filtro lavora sugli embedding già presenti. Ricaricare le schede del browser rimaste aperte per visualizzare il selettore.

## Studio 0.2 su un Mac nuovo o già configurato

Il comando della sezione 5 installa anche OpenCV e LibRaw tramite i pacchetti fissati. L’opzione `--with-voice` verifica la presenza di FFmpeg e lo installa con Homebrew se manca. Sulla prima installazione è necessario l’accesso a Internet per le dipendenze. Con SigLIP già presente sul P3, usa `bash scripts/setup.sh --with-voice` dalla cartella configurata. Per usare i soli strumenti visivi e le note scritte puoi omettere l’opzione audio.

Apri **PhotoMind AI.app** e **Apri Studio fotografico**. Al primo avvio viene creato `data/studio.sqlite3` sul P3. I sette strumenti e le palette usano lo stesso archivio già indicizzato. La prima ricerca di ogni tipo prepara gli indici mancanti. Il microfono può essere abilitato nel browser quando premi Registra. Il plug-in facoltativo di Lightroom è in `extras/PhotoMind.lrplugin`. La procedura è nel [manuale Studio](STUDIO.md).

Il setup 0.2 è stato eseguito in una cartella separata partendo senza ambiente Python, sullo stesso Mac e con il P3 già popolato. Il registro privato conserva i controlli dell’ambiente, delle dipendenze e della build dell’app.

## Aggiornamento dell’interfaccia Studio

Questa revisione modifica gli strumenti nel browser. Su un’installazione Studio 0.2 con P3 già collegato, salva il progetto aperto e ricarica la pagina dopo l’aggiornamento dei sorgenti. I modelli e gli indici esistenti sono riutilizzati. Per verificare l’interfaccia apri Studio, scegli **Progetta la parete** e apri **Come si usa**. Sul telefono la stessa funzione è nel menu **Strumento**.

## Aggiornamento alla ricerca unificata 0.3

L’installazione da zero usa lo stesso `scripts/setup.sh` descritto sopra. Per aggiornare un’installazione funzionante mantieni configurazione, ambiente e P3, chiudi PhotoMind dal pulsante in Galleria, aggiorna i sorgenti, esegui `.venv/bin/python scripts/build_macos_app.py` e riapri l’app. Ricarica le schede del browser già aperte. Al primo avvio viene creata la tabella delle correzioni in `data/studio.sqlite3` sul disco configurato. La versione riusa pesi, catalogo, istogrammi e descrittori esistenti. Se mancano gli indici dei colori o dei dettagli li prepara alla prima ricerca. Per trasferire le correzioni conserva entrambi i database, a servizio chiuso.
