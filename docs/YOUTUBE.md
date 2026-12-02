# Dossier per il futuro video YouTube

## Riprese della versione Mac 0.4

**Domanda di apertura** · Posso ritrovare una fotografia descrivendo un dettaglio e controllare il risultato sul mio Mac? La demo usa un catalogo di 25 JPEG. «Mondello» è il nome della cartella di prova, che contiene sia paesaggi sia ritratti. Pronunciare il nome dello scatto quando si passa a Qwen.

| Posizione nel video | Ripresa | Cosa far vedere |
|---|---|---|
| Apertura | Finder → PhotoMind Studio.app | Si apre una finestra Mac autonoma. Tenere visibili soltanto app e cartelle destinate alla ripresa. |
| Primo avvio | Usa un profilo dimostrativo separato | Scegli il disco, poi Base o Plus. Mostra la stima di download prima della conferma. Sul P3 con i modelli già presenti si vedrà la verifica. |
| Ricerca | Dalla stessa casella scrivi «colori freddi», poi «occhi» | Sul campione in Bilanciata compaiono 19 foto cromatiche e due risultati regionali. Apri il ritaglio e poi la foto intera. |
| Plus | Apri una fotografia adatta alla pubblicazione | Scrivi una domanda verificabile sull’immagine e confronta la risposta con il dettaglio mostrato. Il tempo di attesa fa parte della dimostrazione. |
| Chiusura | Impostazioni AI e posizione del catalogo | Mostra che puoi tornare a Base e riaprire un archivio già presente. Ricorda che i risultati dipendono dalle foto e dalle parole usate. |

**Materiali per il montaggio futuro.** Nella cartella privata del progetto ci sono le catture dei collaudi e le misure. Sono riferimenti tecnici personali. Per il video scegliere esplicitamente le foto da mostrare e riprendere nuovamente le schermate che espongono nomi di file o percorsi personali. Conservare il girato e la voce per la fase di produzione richiesta dall’autore.

I capitoli seguenti raccontano anche l’evoluzione dalle versioni web precedenti.

**Preparato dopo il collaudo del MVP 0.1, il 2 dicembre 2026. Non è stato prodotto, registrato o pubblicato alcun video.** Questo dossier serve a riprendere la produzione quando Giuseppe lo chiederà.

## Idea centrale

Mostrare come un archivio fotografico possa diventare ricercabile con una descrizione naturale, sul proprio Mac e senza inviare le fotografie a servizi AI. Il racconto deve partire da un problema fotografico concreto e arrivare a una dimostrazione reale, con prestazioni e limiti misurati.

Possibile titolo di lavoro: **“Ho costruito un’AI che cerca nelle mie fotografie, tutta sul mio Mac”**. È una proposta editoriale, non un titolo pubblicato.

Pubblico: fotografi e appassionati curiosi di AI locale; non assumere conoscenza di Python o database. Tenere i dettagli tecnici in inserti brevi, con approfondimenti nel repository e nella descrizione quando esisterà GitHub.

## Fatti che si possono mostrare

| Affermazione | Evidenza | Precisazione da mantenere |
| --- | --- | --- |
| “Ho indicizzato 25 fotografie” | Rapporto primo passaggio | È il campione scelto, non tutto l’archivio |
| “Sono serviti circa 29 secondi” | 29,07 s nel benchmark | Esclude 2,81 s di caricamento modello |
| “Una ricerca richiede pochi decimi di secondo” | 0,366 s mediana di 8 query | Dopo il caricamento; il primo avvio può essere più lento |
| “Gli originali sono rimasti intatti” | SHA-256, byte e mtime prima/dopo | Verifica sul campione del collaudo |
| “Modelli e cache sono sul P3” | Configurazione e mount UUID | Nome reale rilevato, nessun fallback interno |
| “Funziona senza consultare servizi AI” | Caricamento e ricerca con socket Python bloccati, zero tentativi | Non confondere con un test di isolamento completo del sistema operativo |
| “Sa trovare una scena dalla descrizione” | 7 query diagnostiche, tutte top-1 attese | Non dichiarare 100% di accuratezza generale |
| “Non reindicizza tutto da capo” | Secondo passaggio: 0 nuovi embedding, 25 invariati | Rilegge ancora hash e immagini, circa 10,45 s |

Fonte dei numeri: `COLLAUDO.md` e JSON originali in `private/reports/`. Se la versione cambia, aggiornare misure e schermate prima di registrare. Non riutilizzare i numeri 0.1 come risultati di una release diversa.

## Struttura proposta, circa 12 minuti

| Tempo indicativo | Scena | Materiale da preparare al momento della produzione |
| --- | --- | --- |
| 0:00–0:40 | Una descrizione ritrova subito una fotografia | Registrazione reale della query “una persona dietro una grata metallica” |
| 0:40–2:00 | Il problema: ricordare una scena senza sapere nome/cartella | Parlato del fotografo, esempio concreto nell’archivio |
| 2:00–3:30 | Come funziona: immagini e parole nello stesso spazio | Diagramma semplice sorgente → vettore → ricerca; distinguere encoder e LLM |
| 3:30–5:00 | Il Mac, il P3 e l’installazione | Hardware, cartella progetto, script e controllo del volume; niente credenziali |
| 5:00–7:30 | Demo completa | Galleria, query, anteprima, simili, nuova indicizzazione su campione predisposto |
| 7:30–9:00 | Tempi, memoria e originali | Grafici derivati dai rapporti reali, spiegazione delle unità |
| 9:00–10:30 | Cosa succede quando manca un requisito | Errore simulato di configurazione/disco, senza espellere P3 durante scritture |
| 10:30–12:00 | Limiti e prossime fasi | Soggetto assente, panoramiche, qualità; Plus nella versione desktop, Synology e Proxmox come sviluppi futuri |

La durata e il ritmo sono ipotesi da adattare al parlato. Non è stato generato un copione definitivo o un montaggio.

## Sequenza dimostrativa già verificata

1. Aprire PhotoMind AI.app e mostrare le 25 immagini.
2. Cercare “persone su una scala mobile”: il relativo scatto compare per primo.
3. Cercare “un musicista di strada con una chitarra”: il relativo scatto compare per primo.
4. Cercare “una persona dietro una grata metallica”: mostrare i due scatti iniziali della sequenza.
5. Aprire il primo, premere **Trova fotografie simili** e mostrare lo scatto vicino come primo risultato.
6. Reindicizzare la cartella e mostrare “0 nuove, 25 già presenti”. Non presentare questo passaggio veloce come prima indicizzazione.
7. Confrontare “occhi” e “un orso polare nella neve” in modalità Bilanciata. Sul campione del 2 dicembre la prima query isola il ritratto, la seconda restituisce zero foto. Spiegare che anche un risultato sopra soglia può essere un falso positivo.
8. Mostrare il rapporto di integrità e chiudere il servizio con **Chiudi PhotoMind**.

Queste query sono un percorso dimostrativo noto. Per una prova convincente aggiungere al momento della registrazione query nuove scelte da Giuseppe e mantenere anche gli eventuali risultati imperfetti.

## Asset già disponibili

- `private/screenshots/photomind-desktop.png`: galleria, formato desktop.
- `private/screenshots/photomind-search.png`: risultati della ricerca della grata.
- `private/screenshots/photomind-mobile.png`: layout stretto, senza implicare accesso LAN da telefono.
- `private/screenshots/icon-from-bundle.png`: icona estratta dall’app realmente costruita.
- `private/screenshots/contact-sheet.jpg`: provino del campione usato per la verifica, per preparazione interna.
- `private/reports/sample-validation.json`: misure originali e query.
- `private/reports/semantic-diagnostic.json`: sette controlli mirati.
- `private/reports/offline-verification.json`: verifica applicativa offline.
- `ARCHITETTURA.md`: flusso tecnico da semplificare in una grafica.

Le schermate private contengono fotografie e percorsi personali; conservazione nel progetto non significa scelta editoriale per la pubblicazione. Al momento del video selezionare un campione pubblicabile e inquadrare soltanto i contenuti desiderati. Nessun asset è stato inviato a YouTube o a un servizio di montaggio.

## Materiale ancora da produrre, solo su richiesta

Parlato in camera, acquisizione schermo della versione definitiva, eventuali riprese Mac/P3, grafici con i dati aggiornati, sigla, musica, sottotitoli, copertina, descrizione e capitoli. Non sono state consumate risorse di sintesi vocale e non è stata usata la chiave ElevenLabs. Il repository remoto andrà citato solo dopo la sua effettiva creazione.

## Cautele narrative

Non chiamare SigLIP 2 “un ChatGPT locale che descrive tutte le foto”: produce embedding e ricerca. Nella versione desktop 0.4 Qwen è disponibile in Plus. Proxmox e Synology restano evoluzioni future. Non trasformare il coseno in percentuale di accuratezza. Non estrapolare tempi a 50.000 foto senza un nuovo benchmark.

Il punto interessante del racconto è il percorso verificabile: requisito, scelte, prototipo, misure, limiti e prossima decisione. Conservare anche la distinzione tra programma funzionante e prodotto già validato su un archivio completo.

## Materiale disponibile dopo il collaudo Studio 0.2

Per aprire il futuro video puoi mostrare un ritaglio della grata di Mondello, chiedere «da quale fotogramma viene?» e confrontare il perimetro proiettato con i due scatti vicini. Nel campione la prova ha recuperato 20 originali noti su 20 e si è astenuta davanti ai due controlli estranei. Conservare queste condizioni nel racconto.

Una seconda scena può legare la ricerca al linguaggio del fotografo. Mostra una foto scelta per un tocco d’arancio, passa dalla soglia del 2% al 30% e attiva **Mostra dove**. Poi cerca **Tramonto** per mostrare come una palette possa collegare un interno e un esterno. Il campione ha prodotto tre, due e una foto alle soglie arancio del 2%, 10% e 30%.

Per raccontare una scelta autentica conserva in un tuo progetto il confronto A/B, il ritaglio e la tua spiegazione. L’esportazione FCPXML lascia disponibili le immagini e la voce per il montaggio futuro. Gli audio del collaudo sono simulati. La parete usata nella prova browser era una dimostrazione di scala su uno sfondo campione. Una parete espositiva misurata e una prova di stampa fisica darebbero immagini documentarie da acquisire quando deciderai di produrre il video. Gli esiti ripetibili sono nel capitolo Studio del [collaudo](COLLAUDO.md).

## Dimostrazione verificata per una futura ripresa della versione 0.3

Partire dalla galleria vuota di filtri e scrivere **colori freddi**. Sul campione Mondello in Bilanciata compaiono 19 foto e il primo scatto ha il 76% della superficie nei toni richiesti. Passare a **occhi**, aprire i due ritagli e tornare alle foto intere. Per mostrare come si corregge una ricerca usare il servizio di prova e annullare la scelta alla fine. Le immagini con persone richiedono la selezione editoriale del proprietario prima di qualsiasi uso pubblico.

### Esempio verificabile per spiegare un limite di Plus

Il test sul ritratto frontale `_DSF8429-Modifica.jpg` ha ottenuto una risposta corretta sui due occhi visibili. Nella veduta marina `_R005416.JPG`, Qwen ha riconosciuto che non si distingue alcun occhio. Al pianoforte, in `_DSC6977-Modifica.jpg`, ha risposto «Due occhi» anche se nell’ingrandimento un solo occhio è chiaramente distinguibile. Per una dimostrazione onesta si possono confrontare risposta e dettaglio, scegliendo fotografie autorizzate per il canale. Riportare la domanda e la risposta della registrazione effettiva.
