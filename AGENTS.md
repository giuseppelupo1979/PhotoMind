# PhotoMind AI — istruzioni per chi prosegue

## Pubblicazione GitHub

La pubblicazione del repository pubblico PhotoMind nell’account giuseppelupo1979 è stata autorizzata il 2 dicembre 2026. La release Mac è `v0.4.0-macos`. Conservare fuori da Git foto, modelli, database, configurazioni e rapporti privati.

## Desktop 0.4 e precedenza delle scelte esplicite

La cartella `Mac-Standalone` contiene app, build e sorgenti nativi. Nel prodotto generale è ammesso il disco interno quando lo sceglie espressamente la persona al primo avvio. Per Giuseppe e per i collaudi reali dei modelli usare il P3. Il download esplicito di Qwen sul P3 per il collaudo Plus è stato autorizzato il 2 dicembre 2026. Non precompilare le preferenze personali durante i test. Il vincolo specifico di volume esterno del launcher storico continua ad applicarsi a quel launcher.

Leggere prima `docs/HANDOFF_LLM.md`, `docs/COLLAUDO.md` e `docs/ARCHITETTURA.md`.

## Vincoli dell’utente

1. Tutti i pesi e le cache dei modelli AI devono restare sul disco esterno P3 verificato tramite UUID. Mai usare il disco interno come ripiego, neppure per risolvere un errore temporaneo.
2. Eseguire `Storage.activate()` prima di importare librerie AI. Non usare `from_pretrained(repo_id)` durante inferenza: solo directory locale, `local_files_only=True`, `trust_remote_code=False`, safetensors.
3. Non modificare foto, metadati, cataloghi Lightroom o librerie Foto. Selezionare un campione indicato dall’utente prima di analizzare archivi nuovi.
4. Repository e documentazione devono rimanere completi nella cartella di lavoro. Aggiornare manuale, installazione, registro, collaudo e handoff insieme alle modifiche.
5. SigLIP 2 prima; Qwen3-VL 8B quantizzato solo in una fase successiva alla validazione. Non scaricare il VLM come parte automatica di setup.
6. Non creare/pubblicare repository GitHub, siti o video finché l’utente non lo richiede. Il dossier YouTube è preparazione per una richiesta futura.
7. Ogni app distribuita deve avere l’icona dedicata realmente incorporata nel bundle. Ricostruirla con `scripts/build_macos_app.py`.
8. Dati personali, schermate fotografiche, modelli e configurazione macchina non vanno aggiunti indiscriminatamente a Git. `docs/private/` è locale e intenzionalmente esclusa.

## Eccezioni ed equilibri dichiarati

- Il plug-in facoltativo `extras/PhotoMind.lrplugin` crea una raccolta nel catalogo Lightroom aperto, dopo una conferma esplicita della persona. È l’unica scrittura ammessa in un catalogo di terzi: non estenderla a metadati, sviluppo o file.
- `Storage.guard()` ripete `diskutil` al massimo ogni `IDENTITY_TTL` secondi finché il dispositivo del mount non cambia. Non allungare il TTL e non togliere i controlli locali (mount, `st_dev`, disco interno, link simbolici, spazio) senza misure e senza aggiornare il collaudo.

## Metodo di lavoro

Usare `.venv/bin/python`, Python 3.13 arm64, `requirements.lock`. Nessun aggiornamento opportunistico delle dipendenze. Avviare il servizio solo su loopback. Salvare i rapporti operativi sul P3. Prima di concludere, eseguire i test pertinenti e verificare l’interfaccia se è cambiata. Distinguere sempre test unitari, prove sul campione e valutazione soggettiva della pertinenza.

Un’espulsione fisica del P3 durante scritture non fa parte dei test automatici: il disco contiene altri dati dell’utente. Simulare l’assenza o l’UUID errato senza smontare il volume.
