# PhotoMind AI

Un archivio fotografico interrogabile in linguaggio naturale, interamente sul Mac. Studio 0.3.0, collaudato il **2 dicembre 2026** su Mac Studio M1 Max con 32 GB di memoria.

**Regola fondamentale: tutti i pesi e le cache AI gestiti da PhotoMind risiedono sul disco esterno configurato. Se il disco manca, l’app si ferma. Gli originali fotografici vengono soltanto letti.**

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

Ricerca testuale in italiano, fotografie simili, galleria e anteprime, indicizzazione incrementale, SQLite persistente, verifiche SHA-256 degli originali, metriche locali, interfaccia italiana e avvio dal Finder. SigLIP 2 Base FixRes 224 gira su GPU Apple MPS. Qwen3-VL non è installato.

La ricerca testuale mostra soltanto le foto che raggiungono la soglia del profilo scelto (Bilanciata, Stretta o Ampia). Può restituire zero risultati. Il punteggio non è una probabilità. Il limite iniziale è 50 foto per operazione, regolabile fino a 200: questa versione serve a validare il metodo prima di estendere l’archivio.

## File locali e pubblicazione futura

Sorgenti e documentazione generale sono versionabili. `config.local.json`, `.venv`, l’app generata, `runtime/` e `docs/private/` restano nella cartella di lavoro ma sono esclusi da Git. In `docs/private/` si conservano rapporti con percorsi personali, schermate e dettagli della macchina. Modelli, database e anteprime stanno sul disco esterno e non entrano nel repository.

Il repository Git è locale. Nessun repository GitHub viene creato o pubblicato in questa fase. La scelta della licenza del codice e del materiale da rendere pubblico sarà affrontata quando sarà richiesta la pubblicazione.
