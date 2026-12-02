# Sviluppo e manutenzione

## Struttura versionabile

```text
PhotoMind/
  README.md                punto di ingresso
  AGENTS.md                vincoli per gli agenti futuri
  CHANGELOG.md             cronologia verificata
  pyproject.toml           metadati e dipendenze dirette
  requirements.lock        versioni esatte anche delle dipendenze transitive
  photomind/
    storage.py engine.py catalog.py server.py cli.py launcher.py
    web/                   HTML, CSS, JS e icona SVG
  scripts/
    setup.sh               installazione ripetibile
    start.sh test.sh        avvio e test
    build_macos_app.py      icona e bundle .app
    benchmark_sample.py    campione scelto, impronte, tempi, memoria
    verify_offline.py      prova inferenza con socket Python bloccati
  tests/                   unit test e integrazione API con encoder sintetico
  docs/                    manuale, installazione, architettura, collaudo, handoff
    private/               evidenze personali escluse da Git
```

Locali e generati: `.venv/`, `config.local.json`, `PhotoMind AI.app/`, `runtime/`. I dati operativi veri non sono in questa struttura: si trovano sul volume esterno verificato.

## Ambiente di lavoro

Usare sempre `.venv/bin/python`, non il Python di sistema o quello predefinito da Homebrew. L’installazione modificabile collega il codice corrente al comando `photomind`; dopo modifiche Python riavviare il servizio. Non è attivo un auto-reload che possa importare librerie prima di configurare lo storage.

Comandi principali:

```bash
bash scripts/setup.sh --volume "/Volumes/NOME REALE"
bash scripts/test.sh
.venv/bin/python -m photomind doctor
.venv/bin/python -m photomind serve
.venv/bin/python scripts/build_macos_app.py
```

Il sistema operativo può richiedere permessi per accedere a Desktop/Documenti. Non modificare permessi dell’intero disco o disabilitare controlli macOS per aggirare un errore.

## Test e loro significato

`tests/test_storage.py` verifica identità, disco interno rifiutato, assenza del volume senza creazione di directory, deviazioni tramite symlink, override delle cache e mancanza dei pesi.

`tests/test_catalog.py` verifica persistenza, integrità degli originali sintetici, passaggio incrementale, rilevamento cambiamenti anche con mtime conservato, ordinamento matematico, esclusione della foto selezionata, file mancanti/corrotti, limiti, cambio modello ed EXIF.

`tests/test_server.py` prova API, indicizzazione in background, ricerca, anteprime, errori, origine/host e token delle richieste. Questi test usano un encoder di colori sintetico; non dimostrano la qualità semantica di SigLIP.

Per collaudare la qualità reale occorre il modello sul P3 e un campione autorizzato. `benchmark_sample.py` esegue due passaggi e query diagnostiche, salvando rapporti JSON. Non ridichiarare come “primo passaggio” un’esecuzione su un indice già popolato: leggere i contatori `indexed`/`unchanged`.

`verify_offline.py` imposta un blocco dei socket Python prima di caricare il modello. Verifica zero tentativi di connessione e almeno un risultato. È un test applicativo, non un firewall di sistema. Richiede un indice non vuoto.

## Modificare modello o preprocessing

Un cambio di modello, revisione, risoluzione o trasformazione può rendere incompatibili tutti i vettori. Aggiornare `model_key` e prevedere una migrazione/nuovo indice. Non riutilizzare i vecchi embedding in silenzio. Backup dei dati con servizio fermo; il MVP rifiuta il mismatch e non implementa una migrazione automatica.

Per aggiungere Qwen3-VL: introdurre un adapter separato, usare storage esterno già validato, definire modello e quantizzazione esatti, testare consumo memoria insieme a SigLIP, limitare l’analisi alle foto selezionate e conservare descrizioni con modello/versione/prompt. Non far partire download di più GB all’apertura dell’app.

## Modificare dipendenze

`requirements.lock` è un elenco esatto ottenuto dall’ambiente funzionante, non un lock crittografico con hash di ogni wheel. Non è una promessa di disponibilità perpetua su PyPI. Per una distribuzione riproducibile nel lungo periodo si può aggiungere un wheelhouse arm64 verificato sul P3 e un lock con hash.

Ogni aggiornamento richiede ambiente di prova separato, suite, collaudo MPS e confronto di ranking/preprocessing. Aggiornare sia `pyproject.toml` sia `requirements.lock`, registrare il motivo e conservare i risultati precedenti. È presente un avviso di deprecazione Starlette sul test client httpx: i test passano; valutarne la migrazione in un aggiornamento dedicato.

## Bundle e icona

`build_macos_app.py` disegna l’icona originale di PhotoMind, genera tutte le taglie macOS (16–1024 px), costruisce `.icns` con `iconutil` e la registra in `CFBundleIconFile`. Il bundle contiene un launcher shell; l’ambiente Python è nella cartella del progetto. Per spostare o distribuire il progetto ricreare ambiente e app.

Non c’è firma Developer ID, notarizzazione o installer universale. La release è locale. Prima di distribuirla ad altri, definire packaging, firma, licenza e bootstrap dei prerequisiti; non presentare questo launcher come un binario autonomo.

## Git locale e futura pubblicazione

Il repository locale conserva codice e documentazione generale. La directory `docs/private/` resta disponibile sul Mac, esclusa da Git per non pubblicare percorsi personali e fotografie insieme ai sorgenti.

Prima della futura richiesta di GitHub: controllare `git status --ignored`, ispezionare `git ls-files`, decidere visibilità/licenza e scegliere eventuali screenshot pubblicabili. Non aggiungere `.venv`, configurazioni, database, modelli o credenziali. Il modello si recupera dalla revisione ufficiale fissata; non va caricato come grande file Git.

Nessun workflow GitHub richiede accesso alle fotografie dell’utente. Una CI futura può eseguire i test sintetici, lasciando i collaudi MPS/campione in una procedura locale.

## Procedura per una nuova release

1. Leggere handoff, vincoli e problemi aperti.
2. Controllare disco e ambiente con `doctor`, senza cambiare configurazione automaticamente.
3. Implementare la modifica mantenendo compatibilità o migrazione esplicita dell’indice.
4. Eseguire i test pertinenti; se cambia l’inferenza, ripetere una prova reale sul campione.
5. Se cambia l’interfaccia, verificare ricerca, anteprima, simili, indicizzazione, errori e layout stretto.
6. Aggiornare documentazione e risultati distinguendo misure nuove e storiche.
7. Ricostruire il bundle se cambia il launcher o l’icona.
8. Registrare un commit locale e una versione. Pubblicare solo quando richiesto.

