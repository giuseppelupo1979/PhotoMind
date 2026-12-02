# Passaggio di consegne per il prossimo LLM

## Stato corrente · revisione 0.4.1

Il 2 dicembre 2026 Claude Opus 5.5 ha rivisto tutto il codice e applicato le correzioni elencate nel registro 0.4.1: guardie dello storage con verifica UUID in cache per 3 s, lettura immagini centralizzata in `photomind/imaging.py` con conversione sRGB, indicizzazione oltre il limite, ricollegamento delle foto spostate, pulizia dell’archivio, preparazione delle cache Studio, motore Mac concorrente e riavviabile, conferma per swipe e ricaricamento nello Studio. Le misure sono nell’ultima sezione del collaudo. Il DMG 0.4.1 è pubblicato nella release v0.4.1-macos. Da fare: provare a mano nell’app swipe con modifiche non salvate e riavvio del motore dopo un’interruzione, scegliere una licenza per il codice, valutare un FFmpeg in licenza LGPL o la conversione audio con AVFoundation.

## Stato corrente · app Mac 0.4

Partire da [Mac-Standalone/README.md](../Mac-Standalone/README.md). La versione desktop è autonoma e le scelte del primo avvio sono esplicite. Sul Mac personale tutti i pesi e le cache sono sul P3. La preparazione Plus approvata dall’utente ha installato sul P3 il checkpoint Q4_K_M e il proiettore Q8_0. Le prove hanno usato preferenze separate. L’eseguibile Mac apre il wizard per il proprietario. La configurazione della versione web resta indipendente. Prima di una distribuzione pubblica restano firma Developer ID, notarizzazione e collaudo su altri Mac. I capitoli riferiti a 0.1–0.3 ricostruiscono lo stato di quelle versioni.

**Versione web di riferimento:** PhotoMind Studio 0.3.0, 2 dicembre 2026. **Ambito:** MVP locale su Mac, non piattaforma distribuita. Leggere `AGENTS.md` prima di intervenire.

## Punto di ripresa della ricerca 0.3

La galleria interroga `GET /api/studio/search`. Un solo SigLIP, l’indice regionale e il motore cromatico servono soggetti, dettagli, colori e richieste miste. Vedere il manuale e l’ultima sezione del collaudo. Le correzioni esplicite restano sul P3. Per la prossima valutazione chiedere al fotografo quali immagini si aspetta per ciascuna frase prima di cambiare soglie. Confrontare risultati pertinenti mostrati, intrusi e pertinenti persi su foto separate da quelle usate per tarare le regole. L’installer desktop multipiattaforma e il VLM restano fasi distinte.

## Punto di ripresa dello Studio

Leggere [manuale Studio](STUDIO.md), [architettura](ARCHITETTURA.md) e il capitolo 0.2 del [collaudo](COLLAUDO.md). Nel repository sono presenti sorgenti backend e browser, decoder RAW, plug-in Lightroom facoltativo e test ripetibili. La funzione 5 e le quattro proposte separate per YouTube restano idee. Il diario esportabile è operativo. Le query cromatiche interpretano parole, preset o un campione di regione senza un nuovo modello AI.

Per cambiare caratteristiche o quantizzazione dei descrittori dello Studio, creare una nuova chiave cache e aggiungere un test. I progetti usano ID del catalogo, revisioni e salvataggio esplicito. Preservare catalogo, database Studio ed esportazioni nei trasferimenti. Prima di dichiarare verificata una fotocamera, una stampa o un montaggio finale, acquisire il relativo riscontro reale.

## Interfaccia fotografica

La navigazione usa otto azioni in `web/studio.html` e un menu nativo sotto 741 px. `web/studio.js` sposta una sola coppia di selettori A/B nello strumento attivo; questo mantiene le scelte durante i cambi di pannello. I risultati e i confronti aprono un dialogo nativo, che conserva anche mappe e riquadri. Una seconda finestra serve per scegliere per immagine. Le dimensioni dei canvas interattivi devono restare coerenti con le coordinate normalizzate dei ritagli. Conservare navigazione da tastiera, focus di ritorno, testo visibile e alternativa al trascinamento. Il percorso browser di regressione è in `scripts/check_studio_ui.cjs`.

## Intento dell’utente

Giuseppe vuole cercare nel proprio archivio fotografico in linguaggio naturale, mantenendo elaborazione e dati locali. Tutti i pesi e le cache AI devono stare sul P3. La cartella di lavoro deve contenere sorgenti, manuale completo, istruzioni da zero e tutto il necessario perché un altro LLM prosegua. In futuro desidera un video YouTube completo; ora è stato preparato soltanto un dossier. Il repository pubblico è https://github.com/giuseppelupo1979/PhotoMind. La release v0.4.1-macos contiene il DMG corrente; v0.4.0-macos resta disponibile.

## Stato da cui ripartire

- Repository locale nella cartella `PhotoMind` dentro `codice` sul Desktop. Non assumere che il percorso del Desktop esista su un altro Mac.
- Configurazione personale in `config.local.json`, esclusa da Git. Il P3 è stato trovato realmente come `/Volumes/P3 Plus 4TB`, APFS esterno, circa 953 GB liberi al controllo iniziale. UUID e snapshot macchina sono nei file locali, non da ricreare a memoria.
- Mac Studio M1 Max, 32 GiB; macOS 27.2.1; Python 3.13.18 arm64; PyTorch 2.10.0 con MPS disponibile.
- SigLIP 2 Base FixRes 224 installato sul P3, revisione fissata. Cache, temporanei applicativi, indice e miniature sul P3.
- 25 JPEG scelti dall’utente indicizzati. Galleria persistente, ricerca italiana, simili, apertura anteprime, avanzamento e chiusura del servizio.
- App locale con icona `.icns` realmente incorporata. Porta **8787**: la 8765 era già usata da un’altra app e non è stata liberata forzatamente.
- Suite sintetica/API passata; benchmark reale, verifica offline applicativa, verifica SHA-256 e installazione in copia pulita eseguiti. Vedere `COLLAUDO.md`, senza trasformare queste prove in una certificazione di ogni scenario.
- Nel collaudo storico 0.3 Qwen3-VL non era ancora scaricato. Synology e Proxmox non modificati. Nessun sito, GitHub remoto o video creato.

## Prima azione consigliata

Leggere `git status`, `README.md`, `docs/COLLAUDO.md`, `docs/ROADMAP.md` e i rapporti in `docs/private/`. Eseguire `.venv/bin/python -m photomind doctor`. Se l’ambiente manca, usare `scripts/setup.sh` con il volume reale. Non importare Transformers prima di `Storage.activate()`.

Avviare l’app già installata e verificare una query conosciuta. Se il servizio è già presente, non lanciare un secondo worker. Se P3 manca, richiederne il collegamento e continuare soltanto le modifiche che non richiedono dati/modelli.

## Invarianti da mantenere

1. UUID verificato prima di creare cache o caricare modelli; symlink nelle directory gestite rifiutati.
2. Nessun modello sul disco interno o download automatico durante la ricerca.
3. Originali aperti in sola lettura. Non scrivere EXIF/XMP né toccare cataloghi Lightroom.
4. Vettori compatibili con `model_key`; cambio modello/preprocessing richiede migrazione.
5. Ranking coseno: nessuna percentuale di “accuratezza” inventata.
6. API solo loopback. Non estendere a `0.0.0.0` senza progettare autenticazione e autorizzazioni.
7. Conservare file personali fuori da Git. La cartella di lavoro è più completa del contenuto da pubblicare.

## Limiti e prossimi passi concreti

Priorità: validazione con l’utente di query e risultati, set più vario, gestione di file spostati/eliminati, paginazione e raccolta di giudizi di pertinenza. Il campione ha molte panoramiche simili: non estrapolare velocità o accuratezza a 50.000 foto.

Poi ottimizzare hashing/decodifica delle immagini invariate e ridurre overhead dei controlli senza indebolire l’identità del volume. Introdurre un lock tra processi prima di orchestrare più worker: la mutua esclusione attuale è nel servizio, non tra tutti i comandi CLI.

Per il VLM: effettuare una fase distinta, selezionare una variante Qwen3-VL 8B quantizzata con licenza/revisione/runtime verificati in quel momento, tutta sul P3; misurare memoria e latenza. Non dare per installati Ollama o MLX dal fatto che ne siano predisposte le variabili cache.

## Dove sono le evidenze

`docs/private/reports/`: rapporti reali, informazioni locali e prove di installazione/offline. `docs/private/screenshots/`: interfaccia desktop, ricerca e layout stretto. Sul P3: `PhotoMind/benchmarks/` e `PhotoMind/logs/`, inclusi manifest degli originali prima/dopo.

I report originali vanno conservati: nuovi benchmark hanno nomi con timestamp. Non sovrascrivere una misura a freddo con un passaggio incrementale attribuendogli la stessa etichetta.

## Cosa non assumere

Non assumere approvazione della qualità da parte dell’utente: è stato eseguito un collaudo tecnico e diagnostico. Non assumere che tutte le estensioni supportate siano state provate con file reali. Non assumere accesso al NAS o a Proxmox. Non assumere che il dossier video autorizzi a registrare, sintetizzare voce o pubblicare. Non assumere che il repository remoto esista.

## Aggiornamento del 2 dicembre dopo la prova utente

La ricerca testo ha tre profili di pertinenza e può dare zero risultati. Per riprodurre la correzione usare “occhi” sul campione Mondello e verificare sia Bilanciata sia Ampia. Vedere la sezione finale di COLLAUDO.md per il limite sui falsi positivi e PROPOSTA-STUDIO.md per le evoluzioni proposte.
