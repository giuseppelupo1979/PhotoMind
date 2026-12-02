# Registro di sviluppo

## Licenza MIT · 2 dicembre 2026

Giuseppe ha scelto la licenza MIT per il codice di PhotoMind. Aggiunti `LICENSE` in radice, il campo `license` in `pyproject.toml` e la sezione Licenza del README. Da questa build il file viene copiato anche nel bundle (`Resources/LICENSE-PhotoMind.txt`).

## 0.4.1 · Revisione del codice · 2 dicembre 2026

Revisione completa del codice eseguita con Claude Opus 5.5 su richiesta di Giuseppe, che ha chiesto di applicare tutte le correzioni proposte.

**Prestazioni.** Ogni guardia dello storage lanciava `diskutil` (circa 150 ms). Ora la verifica completa dell’UUID si ripete al massimo ogni 3 secondi finché il volume mantiene lo stesso numero di dispositivo. Montaggio, dispositivo, disco interno, link simbolici e spazio libero restano controllati a ogni chiamata, e un rimontaggio forza subito la verifica completa. Il secondo passaggio sul campione Mondello scende da 10,45 s a 1,99 s. La ricerca «occhi» a cache calda scende da 0,98 s a 0,035 s. La matrice degli embedding resta in memoria finché il database non cambia. L’indicizzazione precalcola dettagli, colori, luoghi e date dello Studio («Preparazione Studio»).

**Robustezza.** Un’immagine oltre il limite di sicurezza di Pillow viene saltata e segnalata invece di interrompere l’indicizzazione; anche data di scatto e anteprima cromatica non vanno più in errore. HEIC/HEIF è registrato per ogni lettore, non solo per l’indicizzazione. Gli originali con profilo Adobe RGB, Display P3, ProPhoto o altro vengono convertiti in sRGB prima di anteprime, embedding ed esportazioni; le righe già indicizzate con quei profili vengono ricalcolate una sola volta. Caricamento di sfondi e note vocali non blocca più il server.

**Archivio.** L’indicizzazione prosegue oltre il limite: prima le foto nuove, poi quelle modificate, infine la riverifica delle altre. Una foto spostata o rinominata con contenuto identico conserva il proprio numero, quindi progetti e correzioni. **Pulisci archivio** (e `photomind prune`) dimentica le foto cancellate, conserva quelle dei dischi scollegati e quelle usate nei progetti, rimuove anteprime orfane, allegati non usati e vecchie esportazioni.

**App Mac.** Il motore risponde in parallelo: Qwen, download e scansioni lunghe non bloccano più miniature e ricerche. Lo swipe indietro, il ricaricamento e le navigazioni da script chiedono conferma con modifiche non salvate. Se il motore si chiude, la finestra lo dichiara e offre **Riavvia il motore**. Lo stato «modifiche non salvate» arriva da un evento esplicito dello Studio.

**Manutenzione.** Versione 0.4.1 coerente in pacchetto, API e app. Configurazione scritta in modo atomico anche dalla CLI. Codice Python formattato e verificato con ruff. Tredici test nuovi per il catalogo e due per il motore Mac. Il plug-in Lightroom è documentato come eccezione esplicita alla regola di non scrivere nei cataloghi.

**Release.** DMG 0.4.1 ricostruito e pubblicato come v0.4.1-macos. Il bundle include ora `tools/LICENSE-FFmpeg.txt`: il binario FFmpeg di imageio è compilato con `--enable-gpl` e il pacchetto 0.4.0 allegava soltanto la licenza BSD di imageio. I collaudi del bundle e della finestra accettano un catalogo personale più ampio del campione Mondello.

## Pubblicazione GitHub · 2 dicembre 2026

Repository pubblico PhotoMind con sorgenti, manuali, script di build e release Mac di sviluppo. README con installazione dal DMG, scelta dei motori e limiti verificati.

## 0.4.0 Mac · 2 dicembre 2026

AppKit e WebKit locali, motore incluso nel bundle, wizard con scelta esplicita di cartella ed edizione, ripresa dei download, verifica SHA-256, ricollegamento tramite UUID e DMG. Base riusa SigLIP, catalogo e Studio. Plus aggiunge l’analisi visiva locale della foto aperta con Qwen3-VL 8B. La versione web resta alla 0.3.

## 0.3.0 · Ricerca unificata · 2 dicembre 2026

Una sola casella per scene, dettagli con ritaglio, colori e scene con una palette esplicita. Aggiunte le famiglie calde e fredde, la selezione manuale del metodo e le correzioni personali reversibili sul P3. Le panoramiche in galleria possono occupare due colonne più ampie. Nessuna nuova dipendenza.

## Aggiornamento dell’interfaccia Studio 0.2 · 2 dicembre 2026

Rinominati gli otto strumenti per azione e inserite guide operative contestuali. Studio e Galleria usano la larghezza della finestra. I riferimenti A/B e i risultati aprono anteprime grandi. La scelta per immagine, i ritagli a percentuali, i comandi da tastiera e la navigazione compatta facilitano il lavoro senza trascinamento e su telefono. Il confronto del luogo e la parete includono viste di ispezione a tutta finestra.

## 0.2.0 — 2026-12-02

Consegnato Studio locale con ricerca regionale e cromatica, progetti A/B, riscoperte, recupero geometrico degli originali, confronto di riprese, parete quotata e diario FCPXML. Aggiunti decoder RAW, note vocali, prova fisica A4, provino PDF, sequenza TSV e plug-in Lightroom facoltativo. Indici derivati, progetti e media sono sul P3. Manuale, setup, collaudo, handoff e dossier per il canale aggiornati.

## 0.1.0 — 2026-12-02

### Obiettivo e vincoli recepiti

Ripreso il progetto PhotoMind dalla conversazione iniziale. Scelto un MVP locale di ricerca SigLIP 2; VLM, NAS e Proxmox rinviati. Richiesti esplicitamente P3 per tutti i pesi/cache AI, originali intatti, cartella dentro `codice`, documentazione completa, installazione da zero automatizzata e materiale per un futuro video. Nessuna pubblicazione remota in questa fase.

### Verifiche iniziali

Rilevati mount reale `P3 Plus 4TB`, volume esterno APFS e spazio disponibile. Identificati M1 Max/32 GiB/macOS arm64. Il Python predefinito era 3.15; scelto Python 3.13 in ambiente isolato. MPS verificato prima dell’inferenza.

### Implementazione

Creati controllo UUID e guardie storage, gestione cache prima degli import, download esplicito a revisione fissata, caricamento offline safetensors, encoder immagine/testo, indice SQLite, lettura in sola lettura con hash, anteprime, incremento e report. Aggiunti CLI, servizio loopback, protezione Host/Origin/token e interfaccia italiana con galleria, testo, simili, anteprima e indicizzazione in background.

Creati launcher Finder e icona originale multi-risoluzione realmente incorporata nel bundle. Aggiunto arresto del servizio dalla pagina. La porta inizialmente considerata 8765 era occupata da un’altra app; selezionata 8787 senza intervenire sul processo esistente.

### Collaudo e correzioni

Installato SigLIP solo sul P3. Indicizzati tutti i 25 JPEG autorizzati; originali identici per hash/dimensione/data. Misurati 29,07 s per la prima indicizzazione, 0,366 s di ricerca mediana e circa 1,97 GiB di picco RSS. Verificati incremento, qualità diagnostica, offline applicativo, interfaccia e avvio del bundle.

Rafforzati: chiusura esplicita connessioni SQLite, rifiuto symlink anche nei metadati del downloader, manifest completo del modello, preprocessing PIL esplicito, persistenza della cartella scelta dall’interfaccia e protezione degli endpoint mutanti.

### Riproducibilità e documentazione

Fissate dipendenze transitive in `requirements.lock`. Creati setup, avvio, test, build icona/bundle, benchmark campione e verifica offline. Eseguita un’installazione in copia pulita. Preparati manuale, installazione, architettura, sviluppo, collaudo, roadmap, handoff per altri LLM e dossier YouTube dopo il collaudo. Conservate evidenze private fuori dal futuro contenuto GitHub.

### Stato residuo

Qualità da valutare ulteriormente con l’utente su un insieme più ampio. Qwen3-VL non installato; Synology/Proxmox non modificati; nessun GitHub remoto o video creato. Limiti dettagliati in `docs/COLLAUDO.md`.

## 2 dicembre 2026 · aggiornamento ricerca

Introdotti i profili Bilanciata, Stretta e Ampia nella ricerca testuale. Il catalogo applica una soglia assoluta e relativa, anche sulla CLI. La pagina distingue la ricerca senza corrispondenze dall’archivio vuoto. Collaudo sulle 25 immagini del campione con “occhi”, soggetti assenti e scene multiple.
