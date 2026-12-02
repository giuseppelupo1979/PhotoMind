# Fonti tecniche e riproducibilità

Consultate il 2 dicembre 2026. Le misurazioni del progetto provengono dai test locali, non da queste pagine.

- [Model card ufficiale SigLIP 2 Base](https://huggingface.co/google/siglip2-base-patch16-224): uso per retrieval immagine/testo e licenza Apache 2.0 del modello.
- [Revisione esatta usata](https://huggingface.co/google/siglip2-base-patch16-224/tree/75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2): riferimento per pesi, tokenizer e configurazioni.
- [Documentazione Transformers SigLIP 2](https://huggingface.co/docs/transformers/model_doc/siglip2): varianti FixRes/NaFlex, preprocessing, lowercase, 64 token e normalizzazione degli embedding. Il progetto fissa una versione precedente della libreria; la documentazione corrente può evolvere.
- [Backend MPS di PyTorch](https://docs.pytorch.org/docs/stable/notes/mps.html): dispositivo Apple Metal e verifica disponibilità. La prova locale usa `torch.backends.mps.is_available()` e inferenza reale.
- [Variabili ambiente Hugging Face Hub](https://huggingface.co/docs/huggingface_hub/package_reference/environment_variables): percorsi cache, modalità offline e configurazione prima degli import.
- [Homebrew](https://brew.sh/): installazione ufficiale del gestore pacchetti e prerequisiti macOS correnti.
- [Python per macOS](https://www.python.org/downloads/macos/): alternativa per installare Python 3.13 arm64.

Il manifest SHA-256 dei file effettivamente scaricati è accanto al modello sul P3 (`photomind-manifest.json`). I pacchetti installati sono fissati in `requirements.lock`. Nessun contenuto fotografico dell’utente è stato caricato su queste fonti.

