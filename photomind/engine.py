"""No imports with model-cache side effects until Storage.activate has run."""

import hashlib
import json
import time

from .storage import MODEL_ID, StorageError


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024**2), b""):
            h.update(chunk)
    return h.hexdigest()


def download(storage):
    storage.guard(min_free=5 * 1024**3)
    storage.activate(online=True)
    # Hugging Face also creates metadata under local_dir/.cache; validate that path too.
    storage.safe(storage.model_dir / ".cache/huggingface/download")
    if storage.model_dir.exists():
        for existing in storage.model_dir.rglob("*"):
            storage.safe(existing)
    from huggingface_hub import snapshot_download

    snapshot_download(
        MODEL_ID,
        revision=storage.config["model_revision"],
        local_dir=str(storage.model_dir),
        cache_dir=str(storage.path("cache/huggingface/hub")),
        allow_patterns=["*.json", "*.model", "*.safetensors", "README.md"],
        max_workers=2,
    )
    storage.guard()
    manifest = {"model_id": MODEL_ID, "revision": storage.config["model_revision"], "files": {}}
    for path in sorted(storage.model_dir.iterdir()):
        storage.safe(path)
        if path.is_file() and path.name != "photomind-manifest.json":
            manifest["files"][path.name] = {"bytes": path.stat().st_size, "sha256": file_hash(path)}
    if "model.safetensors" not in manifest["files"]:
        raise StorageError("Download incompleto: pesi non disponibili.")
    (storage.model_dir / "photomind-manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def verify_model(storage, full=False):
    storage.guard()
    path = storage.safe(storage.model_dir / "photomind-manifest.json")
    if not path.is_file():
        raise StorageError("SigLIP 2 non installato. Esegui photomind download; non scarico nulla automaticamente.")
    manifest = json.loads(path.read_text())
    if manifest["revision"] != storage.config["model_revision"] or manifest["model_id"] != MODEL_ID:
        raise StorageError("Il modello non corrisponde alla configurazione.")
    required = {
        "config.json",
        "model.safetensors",
        "preprocessor_config.json",
        "tokenizer.json",
        "tokenizer_config.json",
    }
    if not required.issubset(manifest.get("files", {})):
        raise StorageError("Manifest del modello incompleto.")
    for name, expected in manifest["files"].items():
        f = storage.safe(storage.model_dir / name)
        if not f.is_file() or f.stat().st_size != expected["bytes"]:
            raise StorageError(f"File del modello incompleto: {name}")
        if full and file_hash(f) != expected["sha256"]:
            raise StorageError(f"Integrità del modello non verificata: {name}")
    return manifest


class Encoder:
    def __init__(self, storage):
        storage.activate()
        verify_model(storage)
        import torch
        from transformers import AutoModel, AutoProcessor

        self.storage = storage
        self.torch = torch
        if not torch.backends.mps.is_available():
            raise RuntimeError(
                "Accelerazione Apple Silicon MPS non disponibile. Nessun cambio automatico di dispositivo."
            )
        self.device = "mps"
        started = time.perf_counter()
        self.processor = AutoProcessor.from_pretrained(
            str(storage.model_dir), local_files_only=True, trust_remote_code=False, use_fast=False
        )
        self.model = (
            AutoModel.from_pretrained(
                str(storage.model_dir),
                local_files_only=True,
                trust_remote_code=False,
                use_safetensors=True,
                attn_implementation="sdpa",
            )
            .eval()
            .to(self.device)
        )
        torch.mps.synchronize()
        self.load_seconds = time.perf_counter() - started

    def _normalize(self, tensor):
        tensor = tensor.float()
        tensor = tensor / tensor.norm(dim=-1, keepdim=True).clamp(min=1e-12)
        self.torch.mps.synchronize()
        return tensor.cpu().numpy().astype("float32")

    def images(self, images):
        self.storage.guard()
        inputs = self.processor(images=images, return_tensors="pt").to(self.device)
        with self.torch.inference_mode():
            return self._normalize(self.model.get_image_features(**inputs))

    def text(self, query):
        self.storage.guard()
        # Fixed 64 tokens and lowercase match SigLIP 2 training preprocessing.
        inputs = self.processor(
            text=[query.strip().lower()], padding="max_length", max_length=64, truncation=True, return_tensors="pt"
        ).to(self.device)
        with self.torch.inference_mode():
            return self._normalize(self.model.get_text_features(**inputs))[0]
