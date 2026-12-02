# PhotoMind Studio per Mac

App desktop 0.4.0 per Mac Apple Silicon. Il bundle contiene la finestra macOS, il motore di ricerca, Python, llama.cpp e gli strumenti di esportazione. Per utilizzare l’app basta il Finder. L’inizializzazione scarica soltanto i file della scelta confermata. La ricerca e l’analisi successive funzionano offline.

## Installare da zero

1. Scarica **PhotoMind-Studio-0.4.0-arm64.dmg** dalla [release GitHub](https://github.com/giuseppelupo1979/PhotoMind/releases/tag/v0.4.0-macos) e aprilo. Trascina **PhotoMind Studio** in **Applicazioni** o in una tua cartella e aprila. Sul Mac di sviluppo è già disponibile anche dentro **codice → PhotoMind → Mac-Standalone**.
2. Nella finestra **Prepara PhotoMind Studio**, premi **Scegli cartella**. Per usare il disco interno scegli una cartella scrivibile, per esempio dentro Documenti. Per usare un disco esterno seleziona il volume o una sua cartella. PhotoMind conserva i dati in una sottocartella chiamata **PhotoMind**. Se ne scegli una già chiamata così, usa quella esatta.
3. Scegli **Base** o **Plus**. Leggi la destinazione effettiva, lo spazio disponibile e il download stimato. Premi **Prepara l’app**. Una connessione Internet serve per i file mancanti. La preparazione controlla le impronte dei file. Mantieni collegato il disco fino all’apertura della galleria.
4. Se la galleria è vuota, premi **Indicizza una cartella → Scegli cartella nel Finder**. Seleziona le foto, scegli il numero massimo e avvia. Gli originali vengono aperti in lettura. Su un catalogo esistente ritrovi le foto i cui originali sono ancora disponibili.

Sul Mac di Giuseppe, scegli **P3 Plus 4TB → PhotoMind** e l’edizione che preferisci. I pesi già collaudati per entrambe le edizioni sono lì. Scegliendo quel percorso, la preparazione verifica i file prima di aprire il catalogo Mondello esistente. Una cartella diversa identifica un altro archivio.

## Scegliere l’edizione

| | Base | Plus |
|---|---|---|
| Modelli installati | SigLIP 2 Base, circa 1,54 GB | SigLIP 2 e Qwen3-VL 8B, circa 7,32 GB complessivi |
| Galleria e Studio | Scene, dettagli, colori, simili, correzioni, serie, parete ed esportazioni | Le stesse funzioni |
| Domande su una fotografia | Ricerca e ritagli consultabili | Apri una foto → **Chiedi a Qwen sulla foto** → **Analizza sul Mac** |

Qwen usa il modello Q4_K_M e il proiettore visivo Q8_0. Risponde sulla foto selezionata, usando l’anteprima orientata con lato massimo di 1400 pixel. Dopo una ricerca suggerisce una domanda collegata alle parole che hai scritto. Puoi sostituirla, per esempio con «Quale parte della scena riceve più luce?». La risposta può contenere errori. Confrontala con la fotografia prima di usarla in una didascalia. La domanda e la risposta vengono mostrate nella finestra. La galleria continua a usare SigLIP e le misure cromatiche.

## Dischi, cambio edizione e ripristino

Premi **PhotoMind Studio → Impostazioni AI…** o **⌘,**. Puoi passare da Base a Plus sullo stesso disco, tornare a Base o selezionare un altro archivio. Salva prima le modifiche aperte nello Studio. Tornando a Base, i file Plus rimangono disponibili sul disco per una successiva riattivazione.

Sul disco scelto trovi `PhotoMind/models`, `cache`, `tmp`, `data`, `studio` e `thumbnails`. La preferenza che ricorda volume, percorso relativo ed edizione si trova in `~/Library/Application Support/PhotoMind Studio/preferences.json`. Il volume viene riconosciuto tramite UUID. Se manca al riavvio, ricollegalo e premi **Riapri la configurazione salvata**. Se la connessione si interrompe durante il download, ripeti la preparazione scegliendo la stessa cartella. I file parziali recuperabili hanno estensione `.part` e stanno accanto al modello sul disco scelto.

Per cambiare disco conservando l’archivio, chiudi le due versioni di PhotoMind, copia la cartella dati **PhotoMind** sul nuovo disco, poi sceglila nelle Impostazioni AI. Scegliere una cartella vuota crea un nuovo archivio. I riferimenti agli originali conservano i loro percorsi. Conserva una copia delle foto e dei database prima di riorganizzare un archivio.

## Lavorare mentre Qwen risponde

Le domande a Qwen, la preparazione dei modelli e le ricerche lunghe girano in parallelo: miniature, galleria e Studio restano utilizzabili. Qwen risponde a una domanda per volta. Se il motore interno si chiude per un errore, la finestra lo dice e offre **Riavvia il motore**. Le modifiche allo Studio non salvate in quel momento vanno perse. Lo swipe indietro e il ricaricamento della pagina chiedono conferma se ci sono modifiche da salvare.

## Requisiti e collaudo

La build è arm64 con destinazione minima macOS 14. Il collaudo reale è stato eseguito su macOS 27.2.1, Mac Studio M1 Max con 32 GiB. La firma locale ad hoc identifica questa build di sviluppo. Per distribuire al pubblico un installer riconosciuto da Gatekeeper occorre la fase Developer ID e notarizzazione. Il manuale fotografico completo è in [docs/MANUALE.md](../docs/MANUALE.md) e le misure sono in [docs/COLLAUDO.md](../docs/COLLAUDO.md).

## Ricostruire da sorgente

Servono il repository completo, un Mac Apple Silicon, Python 3.13 arm64 e i Command Line Tools di Xcode. Dal Terminale, dentro il repository, esegui:

```bash
bash Mac-Standalone/build.sh
bash Mac-Standalone/package.sh
```

La build installa le dipendenze in un ambiente dedicato, verifica gli SHA-256 dei tre componenti in `components.json`, incorpora l’icona e verifica firma e librerie. I pesi vengono acquisiti dal primo avvio. Per riusare l’ambiente di sviluppo già preparato puoi eseguire `.venv/bin/python Mac-Standalone/build.py` dalla radice. I sorgenti Swift sono in `Sources/`, il gestore dei modelli e il collegamento al catalogo in `Engine/`, i collaudi in `tests/`. Il dossier per riprendere la dimostrazione è in [docs/YOUTUBE.md](../docs/YOUTUBE.md).
