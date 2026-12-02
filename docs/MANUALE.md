# Manuale d’uso — PhotoMind AI 0.2

La galleria offre **Apri Studio fotografico** e **Cerca per colore**. Il [manuale dello Studio](STUDIO.md) spiega strumenti, comandi, formati di esportazione e salvataggio dei progetti.

La Galleria usa tutta la larghezza della finestra. Apri uno scatto e premi Esc per tornare ai risultati. Il pulsante **Indicizza una cartella** si trova sopra le fotografie anche sul telefono. Da **Apri Studio fotografico** trovi otto strumenti, ognuno con una guida **Come si usa**. [Scegliere lo strumento giusto](STUDIO.md#quale-strumento-aprire)

## Che cosa fa

PhotoMind cerca fotografie in base al contenuto visivo e al significato di una descrizione. Non richiede tag precedenti. Il modello SigLIP 2 produce una rappresentazione numerica delle immagini e del testo; l’app confronta queste rappresentazioni.

La versione attuale offre ricerca testuale, foto simili, galleria e indicizzazione persistente. Non genera descrizioni, non conversa sulle foto, non identifica persone e non modifica il catalogo Lightroom. Qwen3-VL è una fase futura.

## Avvio quotidiano

1. Collegare il P3 e attendere che compaia nel Finder.
2. Nella cartella di progetto aprire **PhotoMind AI.app**.
3. Si apre il browser su `http://127.0.0.1:8787`, salvo modifica della porta.
4. Attendere la galleria. Il modello viene caricato alla prima ricerca o indicizzazione: la prima operazione può essere più lenta.

Se PhotoMind è già in esecuzione, l’app riapre la stessa interfaccia. Non occorre lanciare un secondo servizio. L’avvio non è automatico al login del Mac.

La dicitura **Solo sul tuo Mac** indica un servizio locale. Non prova da sola che la GPU abbia già caricato il modello: `doctor` verifica MPS e il primo utilizzo carica il modello.

## Il campione iniziale

Il primo collaudo ha usato i 25 JPEG della cartella scelta dall’utente, senza modificare gli originali. I dettagli personali e i rapporti sono in `docs/private/`. La galleria e l’indice sopravvivono alla chiusura dell’app; non serve reindicizzare a ogni riavvio.

## Aggiungere una cartella

Sopra la griglia delle fotografie premere **Indicizza una cartella**. Incollare il percorso completo, per esempio `/Users/nome/Pictures/Campione`. Le virgolette esterne incollate dal Terminale vengono rimosse dall’interfaccia.

Scegliere il numero massimo: 50 è il valore iniziale, il massimo del MVP è 200 per operazione. Si attraversano anche le sottocartelle, in ordine deterministico. Le cartelle nascoste, i link simbolici e i contenuti delle librerie Foto non vengono attraversati. Se il campione supera il limite, vengono elaborate le prime immagini individuate, non una selezione casuale.

Premere **Avvia indicizzazione**. Il messaggio mostra avanzamento, file corrente, immagini nuove e già presenti. Durante l’indicizzazione la ricerca testuale attende che l’operazione termini. La galleria già indicizzata resta consultabile.

Un’operazione aggiunge o aggiorna le foto nell’indice esistente; non sostituisce la galleria. Un’altra cartella può essere aggiunta in seguito. Il limite è per operazione, non un tetto globale del database; l’interfaccia del MVP non ha ancora paginazione e non è stata collaudata su archivi grandi.

Se alcuni file sono corrotti o non leggibili, il rapporto elenca gli errori e conserva quelli elaborati correttamente. Se il disco esterno scompare o il modello non è disponibile, l’operazione si interrompe invece di cambiare percorso.

### Formati

Riconosciuti: JPEG/JPG, PNG, TIFF, WebP, HEIC/HEIF. Le prove reali di questa release riguardano JPEG; le altre estensioni hanno supporto nel decoder ma non un campione reale certificato in questo collaudo. Sono presenti test sintetici sull’orientamento EXIF.

Sono supportati anche DNG, NEF, ARW, CR2/3, RAF, ORF e RW2 decodificabili da LibRaw. Il test RAW ripetibile usa un DNG sintetico. Video e librerie Foto sono esclusi. Per Lightroom usare esportazioni JPEG del rendering desiderato. Il MVP non legge le regolazioni di sviluppo RAW e non applica una gestione colore ICC completa.

## Cercare per descrizione

Scrivere una frase nel campo di ricerca e premere **Cerca** oppure Invio. Si può descrivere un oggetto, una scena o un rapporto spaziale: “una persona dietro una grata metallica”, “persone su una scala mobile”, “un musicista di strada con una chitarra”.

Usare descrizioni abbastanza concrete. Una lunga storia, nomi privati di luoghi o persone, negazioni e richieste di giudizio artistico possono produrre risultati deboli. La query è limitata a 500 caratteri nell’interfaccia e a 64 token dal modello. SigLIP 2 è multilingue; la pertinenza va verificata sul proprio archivio.

La modalità **Bilanciata**, attiva all’apertura, mostra fino a 24 fotografie sopra la soglia di pertinenza. **Stretta** trattiene soltanto le corrispondenze più forti. **Ampia** recupera anche candidati marginali. Cambiare modalità ripete la ricerca. Se nessuna foto passa il filtro puoi cambiare descrizione o selezionare Ampia. Il tempo mostrato include elaborazione della query e lettura/confronto dell’indice; alla prima ricerca include anche il caricamento del modello.

### Come leggere il punteggio

Il numero sulla scheda è il coseno tra testo e immagine. Bilanciata richiede almeno 0,075 e almeno tre quarti del miglior punteggio della ricerca. Le soglie sono tarate sulle 25 foto del collaudo. Un soggetto piccolo può sfuggire al modello e una scena simile può passare il filtro anche quando manca il dettaglio richiesto.

Da Terminale puoi scegliere il profilo aggiungendo `--relevance ampia`, `--relevance bilanciata` o `--relevance stretta` al comando `search`.

## Aprire una foto e trovare immagini simili

Cliccare sull’immagine per aprire un’anteprima grande. Vengono mostrati nome e percorso dell’originale. L’anteprima è una copia JPEG, con lato massimo di 1400 pixel; non è il file originale alla risoluzione piena.

Premere **Trova fotografie simili** nell’anteprima oppure **Trova simili** sulla scheda. L’app usa il vettore della foto selezionata e restituisce le altre immagini più vicine, escludendo la stessa foto. Questo confronto non richiede una nuova lettura del modello. Premere **Mostra tutte** o **Tutte le fotografie** per tornare alla galleria.

La similarità visiva non è un rilevatore esatto di duplicati. Foto di una stessa sequenza possono apparire vicine anche con soggetti e composizioni diversi.

## Riavvio e modifiche ai file

Reindicizzando la stessa cartella, PhotoMind legge e calcola nuovamente l’impronta SHA-256 per accorgersi anche di cambiamenti con dimensione o data conservate. Se il contenuto è identico e l’anteprima esiste, non ricalcola l’embedding. In questa versione anche le immagini invariate vengono decodificate: un passaggio ripetuto ha quindi un costo residuo.

Le foto spostate o eliminate non vengono cancellate automaticamente dal database, ma i percorsi non più presenti sono esclusi dalla galleria e dai risultati. Reindicizzare il nuovo percorso aggiunge una nuova voce. La gestione di rinomine, spostamenti e pulizia è prevista per una fase successiva.

Se un file viene modificato dopo l’indicizzazione, la ricerca continua a usare l’ultima versione indicizzata fino al nuovo passaggio.

## Chiusura

Premere **Chiudi PhotoMind**, in fondo alla pagina. La richiesta è rifiutata se un’operazione AI è in corso: attendere che finisca. Il servizio si arresta e la memoria del modello viene liberata. Si può poi chiudere la scheda del browser.

Chiudere soltanto la scheda **non** ferma il servizio. Per un avvio da Terminale con `photomind serve`, è possibile usare Ctrl+C nello stesso Terminale. Non scollegare P3 mentre sono in corso indicizzazione o download.

## Dove sono i dati

Nel progetto: sorgenti, `.venv`, configurazione e manuali. Sul volume esterno verificato:

| Cartella | Contenuto |
| --- | --- |
| `PhotoMind/models/` | Revisione fissata di SigLIP 2 e manifest SHA-256 |
| `PhotoMind/cache/` | Cache librerie AI e pacchetti di installazione |
| `PhotoMind/tmp/` | File temporanei delle operazioni applicative |
| `PhotoMind/data/catalog.sqlite3` | Percorsi, impronte, dimensioni ed embedding |
| `PhotoMind/thumbnails/` | Anteprime JPEG, senza scrivere negli originali |
| `PhotoMind/benchmarks/` | Tempi, memoria, errori e prove di integrità |
| `PhotoMind/logs/` | Registri di installazione, download e servizio |

I dati fotografici non vengono caricati su servizi online. Il download iniziale riceve file da Hugging Face; l’installazione delle librerie usa PyPI. L’app normale usa soltanto risorse locali, senza font o script remoti.

## Backup

Fermare prima il servizio. Conservare una copia della cartella progetto (almeno sorgenti, manuali e configurazione) e di `PhotoMind/data/`, `PhotoMind/thumbnails/` e `PhotoMind/benchmarks/` sul P3. I modelli possono essere conservati o riscaricati nella stessa revisione; le cache non sono indispensabili. Un backup del progetto non è un backup degli originali: questi restano dove li ha messi l’utente.

Non copiare un database mentre viene scritto. Per un futuro backup live usare l’API di backup SQLite, ancora non implementata nel prodotto.

## Problemi comuni

| Sintomo | Cosa fare |
| --- | --- |
| P3 non disponibile | Ricollegarlo; verificare che sia montato. Non creare a mano una cartella interna con lo stesso nome. |
| UUID diverso | È un altro disco: seguire una migrazione esplicita, senza disattivare il controllo. |
| Modello non installato/incompleto | Con P3 montato eseguire `photomind download`, poi `verify-model`. |
| MPS non disponibile | Verificare Python arm64, versione macOS e `photomind doctor`; non usare Rosetta. |
| Pagina non raggiungibile | Aprire l’app oppure controllare `logs/server.log` sul P3. |
| Porta già occupata | Modificare `port` in `config.local.json` con app ferma; non terminare processi di altre app. |
| Nessuna immagine supportata | Verificare percorso, formati ed esportazioni JPEG; controllare la compatibilità del RAW con LibRaw ed evitare librerie Foto. |
| Ricerca poco pertinente | Usare descrizioni concrete; confrontare i primi risultati; verificare che il soggetto sia presente. |
| File aggiornato ma risultato vecchio | Reindicizzare la cartella. |
| Spazio insufficiente | Liberare spazio sul P3 con una propria operazione separata; l’app non cancella file né usa l’interno. |
| Foto non leggibili per permessi macOS | Consentire l’accesso alla cartella richiesta nelle impostazioni di privacy, se macOS lo domanda. |

## Comandi di riferimento

```bash
.venv/bin/python -m photomind doctor
.venv/bin/python -m photomind verify-model
.venv/bin/python -m photomind index "/percorso/foto" --limit 50
.venv/bin/python -m photomind search "una descrizione" --limit 12
.venv/bin/python -m photomind serve --open-browser
bash scripts/test.sh
```

Il parametro globale `--config /percorso/config.json` va prima del sottocomando. I comandi restituiscono JSON per essere utilizzati da altri strumenti; i dettagli per lo sviluppo sono in `SVILUPPO.md`.
