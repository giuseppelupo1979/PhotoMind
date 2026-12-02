# Roadmap dopo il MVP

## 0.1 — consegna locale

SigLIP 2 sul P3, indicizzazione e ricerca del campione, galleria, foto simili, persistenza, controlli storage, metriche, bundle con icona, installazione automatica e documentazione. Vedere i risultati in `COLLAUDO.md`.

## Studio 0.2 — consegna locale

Sono operative le funzioni 1–4 e 6–8 e le affinità cromatiche. Sono documentate in [Studio](STUDIO.md).

## Prossime verifiche sulla qualità e la scala

- Raccogliere 10–20 query scelte dall’utente e relativi risultati attesi; definire un insieme di validazione distinto dalle query dimostrative.
- Provare un campione più vario (centinaia, poi migliaia di foto) con foto verticali, panoramiche, scene simili e soggetti assenti.
- Misurare precision@k con giudizi umani, latenza calda/fredda, tempo I/O e memoria.
- Confrontare FixRes 224 con una variante più adatta alle proporzioni/risoluzioni, tenendo indici separati.
- Introdurre paginazione, ripresa controllata, cancellazione dal solo indice, gestione rinomine/mancanti, hash prima della decodifica e lock tra processi.
- Provare RAW reali delle fotocamere di Giuseppe in aggiunta al DNG sintetico; test HEIC/TIFF reali e gestione colore.

## Mac 0.4 · consegnata

Base e Plus sono disponibili nell’app autonoma. È stato collaudato Qwen3-VL 8B Q4_K_M con proiettore visivo Q8_0 su Apple Silicon. Restano da misurare qualità e memoria su raccolte diverse, tempi su altri Mac e utilità di una verifica automatica su più candidati. Oggi Qwen risponde a richiesta sulla singola foto aperta.

## Synology — fase storage

Conservare gli originali sul NAS e leggere esportazioni/anteprime con un accesso dedicato in sola lettura. Misurare prima la latenza del collegamento e le riconnessioni. Definire un’identità stabile per i file, senza affidarsi solo al mount locale SMB. Il database SQLite locale non va spostato direttamente su una share di rete usata da più processi.

## Proxmox — fase servizi

Separare interfaccia/API e coda dei lavori dai worker AI del Mac. Valutare PostgreSQL/pgvector dopo misure di scala. Definire autenticazione, accesso ai file, cifratura delle connessioni, autorizzazioni, backup, osservabilità e gestione del Mac offline prima di aprire il servizio alla LAN. Nessun intervento su Proxmox è stato eseguito in 0.1.

## Distribuzione e racconto

GitHub su richiesta dell’utente: decidere visibilità e licenza, pubblicare sorgenti e manuali generali, installazione automatizzata; escludere modelli, dati fotografici e configurazioni personali. Per la distribuzione pubblica del bundle autonomo restano la firma Developer ID e la notarizzazione.

Il futuro video YouTube parte da `YOUTUBE.md`; produrlo soltanto quando l’utente lo richiede e sulla versione allora collaudata.

La [proposta originale](PROPOSTA-STUDIO.md) conserva anche la funzione 5 rimasta in valutazione.

Per il flusso di produzione di Giuseppe sono proposte quattro [funzioni per il canale YouTube](FUNZIONI-CANALE.md), con un esperimento su una copia di GridfinityPhoto.

## 0.4.1 — revisione del codice

Fatte: guardie dello storage veloci, indicizzazione oltre il limite, rinomine e spostamenti, pulizia dell’archivio, gestione ICC, motore Mac concorrente, test e lint. Restano: DMG 0.4.1 firmato e notarizzato, licenza del codice, prova su archivi da migliaia di foto con paginazione della galleria.
