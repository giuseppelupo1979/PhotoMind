# PhotoMind AI

L’app corrente è **PhotoMind Studio 0.4.1 per Mac Apple Silicon**. Scarica il DMG dalla release oppure costruisci **Mac-Standalone/PhotoMind Studio.app** con gli script inclusi. Al primo avvio scegli disco e motori. **Base** offre ricerca fotografica con SigLIP 2. **Plus** aggiunge domande sull’immagine aperta con Qwen3-VL 8B quantizzato. [Guida desktop e installazione da zero](Mac-Standalone/README.md)

## Schermate

Ricerca «colori freddi» su un catalogo dimostrativo di fotografie stock, ordinate per superficie cromatica e selezione Bilanciata.

![Ricerca cromatica di PhotoMind con fotografie stock di paesaggi costieri](docs/screenshots/ricerca-colori.png)

Studio fotografico con confronto tra due scatti e composizione della serie.

![Studio di PhotoMind con due fotografie affiancate](docs/screenshots/studio-confronto.png)

<details>
<summary>Interfaccia web su schermo stretto</summary>

La galleria adatta i controlli e le fotografie alla larghezza disponibile.

<img src="docs/screenshots/ricerca-mobile.png" alt="Ricerca cromatica nella vista mobile della versione web" width="390">

</details>

I sorgenti sono alla **0.4.1**, revisione del codice del 2 dicembre 2026: indicizzazione ripetuta circa cinque volte più veloce, conversione colore in sRGB, foto spostate riconosciute, pulizia dell’archivio e motore Mac che non si blocca durante le risposte di Qwen. Il DMG della release 0.4.1 contiene queste correzioni. [Dettagli nel registro](CHANGELOG.md)

Le catture mostrano la versione web locale con un catalogo dimostrativo di sole fotografie stock. L’app Mac riutilizza la stessa galleria e gli strumenti dello Studio. Fotografie di Koushalya Karthikeyan, scaricate gratuitamente da Pexels. [Crediti e licenza delle immagini](docs/screenshots/CREDITI.md)

## Scarica e avvia

[Scarica PhotoMind Studio 0.4.1 per Mac Apple Silicon](https://github.com/giuseppelupo1979/PhotoMind/releases/tag/v0.4.1-macos)

1. Apri il DMG e copia **PhotoMind Studio.app** nella cartella Applicazioni.
2. Avvia l’app e scegli esplicitamente la cartella in cui conservare modelli AI, cache e catalogo, sul disco interno o su un disco esterno.
3. Scegli **Base**, con SigLIP 2 (circa 1,54 GB), oppure **Plus**, che aggiunge Qwen3-VL 8B quantizzato (circa 7,32 GB complessivi).
4. Conferma la preparazione e seleziona una cartella di fotografie da indicizzare. La prima installazione richiede Internet per i modelli mancanti. Le ricerche successive funzionano offline.

La build è arm64 con requisito dichiarato macOS 14 o successivo. È stata provata su Mac Studio M1 Max con 32 GiB e macOS 27.2.1. La firma è locale ad hoc. Per la distribuzione riconosciuta da Gatekeeper restano Developer ID e notarizzazione.

Plus permette di porre domande sulla foto aperta. Nel collaudo Qwen ha contato due occhi anche in uno scatto di profilo in cui se ne distingue chiaramente uno. Confronta la risposta con la fotografia. [Risultati e limiti del collaudo](docs/COLLAUDO.md)

## Compila dai sorgenti

```bash
git clone https://github.com/giuseppelupo1979/PhotoMind.git
cd PhotoMind
bash Mac-Standalone/build.sh
bash Mac-Standalone/package.sh
```

Per compilare servono un Mac Apple Silicon, Python 3.13 arm64 e i Command Line Tools di Xcode. [Procedura completa e struttura del bundle](Mac-Standalone/README.md)

La versione web 0.3 e il suo launcher restano disponibili come ambiente di sviluppo separato. Le istruzioni Terminale nelle sezioni seguenti riguardano quella versione.

**Sul Mac di Giuseppe, la destinazione dei pesi e delle cache AI è il P3 selezionato. Se il disco manca, l’app si ferma. Gli originali fotografici vengono soltanto letti.**

## Inizia qui

- [Installazione da zero](docs/INSTALLAZIONE.md): prerequisiti, script automatico, reinstallazione e migrazione.
- [Manuale Studio e affinità cromatiche](docs/STUDIO.md) con esempi di serie, palette, parete ed esportazione in Final Cut.
- [Manuale completo](docs/MANUALE.md): avvio, ricerca, indicizzazione, interpretazione dei risultati e problemi comuni.
- [Architettura e decisioni](docs/ARCHITETTURA.md): modello, storage, database, API e limiti.
- [Sviluppo e manutenzione](docs/SVILUPPO.md): struttura, comandi, test, build e preparazione per GitHub.
- [Passaggio a un altro LLM](docs/HANDOFF_LLM.md): stato verificato, vincoli e prossime attività.
- [Collaudo e misurazioni](docs/COLLAUDO.md): risultati effettivi e limiti delle verifiche.
- [Roadmap](docs/ROADMAP.md): qualità, Qwen3-VL, Synology e Proxmox.
- [Dossier per il futuro video YouTube](docs/YOUTUBE.md): preparazione documentale, senza produzione del video.
- [Registro di sviluppo](CHANGELOG.md) e [fonti](docs/FONTI.md).

## Installazione rapida

Con i sorgenti in questa cartella e un Mac Apple Silicon:

```bash
bash scripts/setup.sh --volume "/Volumes/NOME EFFETTIVO DEL DISCO" --download-model
```

Lo script usa Python 3.13 arm64; se manca e Homebrew è disponibile, lo installa. Verifica prima lo storage e poi crea `.venv`, installa le versioni fissate, scarica il modello soltanto con l’opzione esplicita, esegue i test e costruisce **PhotoMind AI.app** con l’icona incorporata.

Apri **PhotoMind AI.app** da questa cartella. L’interfaccia si apre normalmente su **http://127.0.0.1:8787**. In alternativa:

```bash
bash scripts/start.sh
```

## Galleria e Studio

Studio offre ricerca per dettaglio e colore, versioni A/B, riscoperte, identificazione di originali, confronto di luoghi, pareti in scala e diario delle scelte. La casella principale riconosce scene, dettagli e palette. Prova **colori freddi**, **occhi** e **spiaggia dai toni freddi**. Le correzioni personali sono annullabili e conservate sul P3.

Ricerca testuale in italiano, fotografie simili, galleria e anteprime, indicizzazione incrementale, SQLite persistente, verifiche SHA-256 degli originali, metriche locali, interfaccia italiana e avvio dal Finder. SigLIP 2 Base FixRes 224 gira su GPU Apple MPS. Il VLM si usa nell’edizione Plus della versione desktop.

La ricerca testuale mostra soltanto le foto che raggiungono la soglia del profilo scelto (Bilanciata, Stretta o Ampia). Può restituire zero risultati. Il punteggio non è una probabilità. Il limite iniziale è 50 foto per operazione, regolabile fino a 200: questa versione serve a validare il metodo prima di estendere l’archivio.

## File locali e pubblicazione futura

Sorgenti e documentazione generale sono versionabili. `config.local.json`, `.venv`, l’app generata, `runtime/` e `docs/private/` restano nella cartella di lavoro ma sono esclusi da Git. In `docs/private/` si conservano rapporti con percorsi personali, schermate e dettagli della macchina. Modelli, database e anteprime stanno sul disco esterno e non entrano nel repository.

Il repository pubblico contiene sorgenti, test, script e documentazione. L’installer è nella pagina Releases. Pesi AI, fotografie, database, configurazione personale e rapporti privati restano nella propria installazione. ## Licenza

Il codice di PhotoMind è distribuito con [licenza MIT](LICENSE): puoi usarlo, modificarlo e ridistribuirlo, anche in progetti commerciali, mantenendo l’avviso di copyright. Le dipendenze e i componenti inclusi nel DMG mantengono le rispettive licenze, indicate in [docs/FONTI.md](docs/FONTI.md) e nei pacchetti distribuiti. In particolare FFmpeg è sotto GPL. I modelli SigLIP 2 e Qwen3-VL seguono le licenze dei loro autori. Le fotografie delle schermate hanno [crediti propri](docs/screenshots/CREDITI.md).
