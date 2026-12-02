# Collaudo e misurazioni — 2 dicembre 2026

## Esito e perimetro

Il MVP locale è funzionante sul Mac dell’utente. Il collaudo ha coperto installazione, storage vincolato, inferenza MPS, 25 JPEG scelti dall’utente, ricerca italiana, simili, persistenza, interfaccia desktop/layout stretto e conservazione degli originali. La validazione editoriale della qualità da parte dell’utente e l’estensione a un archivio grande restano fasi successive.

## Ambiente effettivamente verificato

| Voce | Riscontro |
| --- | --- |
| Mac | Apple M1 Max, 32 GiB memoria unificata |
| Sistema | macOS 27.2.1, arm64 |
| Python | 3.13.18 arm64, ambiente virtuale isolato |
| PyTorch | 2.10.0, MPS compilato e disponibile; inferenza reale eseguita |
| P3 | Mount reale `/Volumes/P3 Plus 4TB`, volume esterno APFS scrivibile |
| Spazio iniziale | Circa 953 GB decimali liberi (888 GiB) |
| Modello | SigLIP 2 Base FixRes 224, revisione fissata in configurazione |
| Campione | 25 JPEG, 95.293.159 byte, selezionati dall’utente |
| Database | SQLite persistente sul P3 |

L’UUID completo e lo snapshot locale sono conservati in `docs/private/`. Non è stata modificata la configurazione di altri dischi, di Synology o di Proxmox.

## Prestazioni reali

| Misura | Risultato |
| --- | --- |
| Caricamento modello, processo benchmark | 2,81 s |
| Prima indicizzazione di 25 immagini | **29,07 s**, escluse le 2,81 s di caricamento modello |
| Immagini nuove / errori | **25 / 0** |
| Velocità media primo passaggio | 0,86 immagini/s, I/O e guardie storage compresi |
| Tempo mediano per immagine | 0,86 s |
| P95 per immagine | 1,20 s |
| Secondo passaggio | **10,45 s**, 25 riconosciute, 0 embedding ricalcolati |
| Ricerche testuali, 8 query dopo caricamento | **0,366 s mediana**, da 0,340 a 0,722 s |
| Picco RSS del processo benchmark | **2.019 MiB**, circa 1,97 GiB |
| Memoria GPU allocata riportata da MPS | 1.431 MiB |

RSS e memoria GPU non vanno sommati come se fossero due banchi separati: il Mac usa memoria unificata e le metriche hanno significati differenti. I risultati sono un singolo collaudo su questo campione, non una media statistica su molte sessioni. Non includono una lettura dal NAS. Le foto comprendono panoramiche da 6000×2216 e immagini più grandi; il campione non è rappresentativo di ogni archivio.

Il secondo passaggio conserva lettura, hashing e decodifica ma salta l’encoder. Una nuova prova dall’interfaccia ha riconosciuto tutte le 25 foto in 10,59 s, senza errori.

## Qualità semantica diagnostica

Dopo ispezione visiva del campione sono state scelte sette query con una foto attesa: negozio di artigianato, bambina con luci al pianoforte, musicista con chitarra, scala mobile, ritratto, persona che corre sulla spiaggia, persona dietro una grata. In tutti e sette i casi la prima immagine è risultata quella attesa; per la grata erano accettabili due scatti della sequenza.

Questo è un controllo mirato e non indipendente: **non equivale a un’accuratezza del 100% sull’archivio**. Le query sono state scelte conoscendo le foto. Le ricerche più generiche e quelle con oggetti assenti restituiscono comunque un ordinamento; non c’è un classificatore di assenza. “Fotografia in bianco e nero”, per esempio, non garantisce che ogni risultato sia realmente monocromatico.

La ricerca visiva della foto con grata ha restituito per prima la foto vicina della stessa scena, escludendo correttamente la foto di partenza.

## Integrità degli originali

Per tutti i 25 file sono stati confrontati SHA-256, dimensioni e `mtime_ns` prima e dopo la prima indicizzazione, il passaggio ripetuto e le query del benchmark: **identici**. Il codice apre i sorgenti in sola lettura. Non sono stati scritti EXIF/XMP, modificati file o cataloghi Lightroom, né aperte librerie Foto per modificarle.

I manifest completi sono sul P3 in `PhotoMind/benchmarks/originals-before.json` e `originals-after.json`, con copie locali nelle evidenze private.

## Storage, modello e offline

- Il mount è stato rilevato, non supposto; UUID, natura esterna, APFS, scrivibilità e spazio verificati.
- Pesi e tokenizer installati soltanto sotto `PhotoMind/models/` sul P3; circa 1,54 GB decimali in tutto.
- Cache/temporanei configurati prima degli import AI; nessun fallback interno previsto.
- Verifica SHA-256 completa dei file scaricati eseguita.
- Caricamento e ricerca ripetuti in un processo con i socket Python bloccati: **zero tentativi di connessione** e risultati disponibili. Non è stato spento il Wi-Fi del Mac né applicato un firewall al sistema.
- Assenza del volume, UUID errato, volume interno e symlink sono coperti da test controllati. Non è stato espulso forzatamente il P3 reale durante una scrittura.

## Suite e installazione

**11 test automatici superati**, includendo controlli storage, integrità, incremento, persistenza, immagini corrotte, orientamento, mismatch modello e API/origini/token. Encoder sintetico nei test unitari; le misure precedenti usano SigLIP reale.

`pip check`: nessuna dipendenza incompatibile. Controlli sintattici JavaScript e shell superati. Resta un avviso di deprecazione del test client Starlette/httpx, senza fallimenti.

Lo script `setup.sh` è stato eseguito in una copia pulita, ricreando da zero l’ambiente virtuale e reinstallando tutte le versioni fissate. Diagnostica MPS e test superati. I pacchetti erano disponibili nella cache sul P3; nessun modello è stato scaricato sul disco interno. Non è stato reinstallato il sistema operativo né Homebrew.

## Interfaccia e bundle

Verificati nel browser: galleria da 25 immagini, ricerca italiana, apertura anteprima, foto simili, modulo cartella, reindicizzazione, conteggi e messaggi. Controllo visivo a 1440×1080 e 390×844; nessun errore nella console della pagina PhotoMind durante le prove. Il layout stretto è una verifica visuale: l’app resta accessibile solo dal Mac, non dall’iPhone in LAN.

Il bundle incorpora un’icona `.icns` dedicata con risoluzioni macOS. Avvio dal Finder, arresto del servizio e recupero dell’indice dopo riavvio sono verificati. La porta 8787 è stata scelta perché 8765 era già occupata da un’altra app, lasciata invariata.

## Limiti non coperti

Nessun test di archivio completo, NAS, multiutente, Proxmox, VLM, guasto fisico del P3 o decine di migliaia di immagini. RAW esclusi. HEIC/TIFF/PNG/WebP hanno decoder disponibili ma non un campione reale validato in questa sessione. Mancano cancellazione dall’indice, rinomina automatica, paginazione, lock tra processi e valutazione umana indipendente della pertinenza. Il bundle è un launcher locale, non un’app universale autonoma.

## Evidenze conservate

`docs/private/reports/` conserva JSON e log pertinenti; `docs/private/screenshots/` conserva schermate e icona estratta dal bundle. La fonte principale operativa resta `PhotoMind/benchmarks/` e `PhotoMind/logs/` sul P3. I numeri di questo documento provengono dal primo rapporto, conservato senza sovrascriverlo con le ripetizioni.

## Verifica successiva alla consegna del MVP · filtro di pertinenza

Sul medesimo indice di 25 JPEG, la query “occhi” mostrava 24 risultati nell’interfaccia originale. Dopo la correzione, Bilanciata restituisce soltanto il ritratto (0,08683). Il candidato successivo aveva coseno 0,06012. Ampia restituisce quattro foto e Stretta una. “Una persona dietro una grata metallica” restituisce i due scatti della sequenza, “spiaggia” undici, “un orso polare nella neve” zero. “Una bicicletta” mantiene un candidato a 0,08814 che richiede verifica visiva. Il filtro riduce la coda e può perdere corrispondenze deboli.

Verificati galleria da 25 immagini, ricerca per somiglianza tra le due foto della grata, cambio profilo e messaggio specifico per zero corrispondenze. I punteggi per file sono registrati in `docs/private/reports/soglia-mondello.json`. La suite aggiornata comprende 12 test.
