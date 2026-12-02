# Roadmap dopo il MVP

## 0.1 — consegna locale

SigLIP 2 sul P3, indicizzazione e ricerca del campione, galleria, foto simili, persistenza, controlli storage, metriche, bundle con icona, installazione automatica e documentazione. Vedere i risultati in `COLLAUDO.md`.

## 0.2 — qualità e robustezza dell’archivio

- Raccogliere 10–20 query scelte dall’utente e relativi risultati attesi; definire un insieme di validazione distinto dalle query dimostrative.
- Provare un campione più vario (centinaia, poi migliaia di foto) con foto verticali, panoramiche, scene simili e soggetti assenti.
- Misurare precision@k con giudizi umani, latenza calda/fredda, tempo I/O e memoria.
- Confrontare FixRes 224 con una variante più adatta alle proporzioni/risoluzioni, tenendo indici separati.
- Introdurre paginazione, ripresa controllata, cancellazione dal solo indice, gestione rinomine/mancanti, hash prima della decodifica e lock tra processi.
- Valutare anteprime da RAW senza alterare originali o Lightroom; test HEIC/TIFF reali e gestione colore.

## 0.3 — VLM opzionale

Qwen3-VL 8B quantizzato è un candidato, non una scelta già installata. Verificare al momento runtime Apple Silicon, revisione, licenza e quantizzazione. Valutare MLX/llama.cpp/Ollama in base alle misure reali; evitare molte installazioni concorrenti.

Analisi iniziale soltanto su foto selezionate: descrizione, tag e domande fotografiche. Salvare output insieme a prompt e versione, consentire correzioni umane. Non sovrascrivere l’embedding SigLIP. Criteri di passaggio: qualità utile, latenza sostenibile, memoria compatibile con il lavoro sul Mac e tutti i pesi/cache sul P3.

## Synology — fase storage

Conservare gli originali sul NAS e leggere esportazioni/anteprime con un accesso dedicato in sola lettura. Misurare prima la latenza del collegamento e le riconnessioni. Definire un’identità stabile per i file, senza affidarsi solo al mount locale SMB. Il database SQLite locale non va spostato direttamente su una share di rete usata da più processi.

## Proxmox — fase servizi

Separare interfaccia/API e coda dei lavori dai worker AI del Mac. Valutare PostgreSQL/pgvector dopo misure di scala. Definire autenticazione, accesso ai file, cifratura delle connessioni, autorizzazioni, backup, osservabilità e gestione del Mac offline prima di aprire il servizio alla LAN. Nessun intervento su Proxmox è stato eseguito in 0.1.

## Distribuzione e racconto

GitHub su richiesta dell’utente: decidere visibilità e licenza, pubblicare sorgenti e manuali generali, installazione automatizzata; escludere modelli, dati fotografici e configurazioni personali. Firma/notarizzazione e app realmente autonoma sono un progetto distinto.

Il futuro video YouTube parte da `YOUTUBE.md`; produrlo soltanto quando l’utente lo richiede e sulla versione allora collaudata.

Le proposte emerse dopo la prova utente sono sviluppate in [Dove porterei PhotoMind](PROPOSTA-STUDIO.md). La priorità proposta è il tavolo di editing che conserva le decisioni e permette di confrontare due sequenze.

Giuseppe ha approvato come direzione ricerca per dettaglio, tavolo di editing e riscoperta tra servizi. Nello stesso documento sono descritte cinque ulteriori funzioni in valutazione, ciascuna accompagnata da una prova su un caso reale. Per le nuove proposte il numero indica l’idea e non l’ordine di sviluppo.

Per il flusso di produzione di Giuseppe sono proposte quattro [funzioni per il canale YouTube](FUNZIONI-CANALE.md), con un esperimento su una copia di GridfinityPhoto.
