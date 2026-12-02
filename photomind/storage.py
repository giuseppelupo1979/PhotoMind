"""Only stdlib imports: validate the physical volume BEFORE importing any AI library."""

import json
import os
import plistlib
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = REPO / "config.local.json"
MODEL_ID = "google/siglip2-base-patch16-224"
MODEL_REVISION = "75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2"
# diskutil costs about 150 ms. The full UUID check is repeated at most this often while
# the mount keeps the same device number; any remount or device change forces it at once.
IDENTITY_TTL = 3.0


class StorageError(RuntimeError):
    pass


def disk_info(path):
    try:
        result = subprocess.run(
            ["/usr/sbin/diskutil", "info", "-plist", str(path)], check=True, capture_output=True, timeout=15
        )
        return plistlib.loads(result.stdout)
    except Exception as exc:
        raise StorageError(f"Impossibile verificare il disco {path}: {exc}") from exc


def validate_identity(info, uuid):
    if info.get("VolumeUUID", "").upper() != uuid.upper():
        raise StorageError("Il volume collegato non è il P3 configurato (UUID diverso).")
    if info.get("Internal") is not False or not info.get("MountPoint"):
        raise StorageError("È richiesto un volume esterno montato.")
    if info.get("FilesystemType") != "apfs" or not info.get("WritableVolume"):
        raise StorageError("Questo MVP richiede il volume APFS scrivibile verificato.")


class Storage:
    def __init__(self, config_path=DEFAULT_CONFIG):
        self.config_path = Path(config_path)
        if not self.config_path.is_file():
            raise StorageError("Configurazione assente. Esegui prima photomind configure --volume PERCORSO.")
        self.config = json.loads(self.config_path.read_text())
        self.uuid = self.config["volume_uuid"]
        self.mount = self.locate()
        self.root = self.mount / "PhotoMind"
        self.guard()

    def locate(self):
        hint = Path(self.config["mount_hint"])
        candidates = [hint] + [p for p in Path("/Volumes").iterdir() if p != hint and not p.is_symlink()]
        for path in candidates:
            if not path.is_dir() or not os.path.ismount(path):
                continue
            try:
                info = disk_info(path)
                if info.get("VolumeUUID", "").upper() == self.uuid.upper():
                    validate_identity(info, self.uuid)
                    return Path(info["MountPoint"])
            except StorageError:
                continue
        raise StorageError("P3 non disponibile. Ricollega il disco: nessun percorso interno verrà usato.")

    def confirm_identity(self, check):
        """Run the expensive diskutil check when the cached proof is stale or the device changed."""
        device = self.mount.stat().st_dev
        verified = getattr(self, "_verified", None)
        now = time.monotonic()
        if verified is None or verified[0] != device or now - verified[1] > IDENTITY_TTL:
            self._verified = None
            check(disk_info(self.mount))
            self._verified = (device, now)
        return device

    def guard(self, min_free=0):
        if not self.mount.is_dir() or not os.path.ismount(self.mount):
            self._verified = None
            raise StorageError("P3 è stato scollegato. Operazione interrotta.")
        device = self.confirm_identity(lambda info: validate_identity(info, self.uuid))
        if device == Path("/").stat().st_dev:
            raise StorageError("Rifiutato il disco interno.")
        # Reject all symlink redirects in managed directories, including model snapshots.
        self.safe(self.root)
        if shutil.disk_usage(self.mount).free < min_free:
            raise StorageError("Spazio insufficiente sul P3. Nessun fallback sul disco interno.")

    def safe(self, path):
        path = Path(path)
        try:
            relative = path.relative_to(self.mount)
        except ValueError as exc:
            raise StorageError("Percorso esterno al P3 rifiutato.") from exc
        cursor = self.mount
        for part in relative.parts:
            if part in ("..", "."):
                raise StorageError("Percorso non valido.")
            cursor = cursor / part
            if cursor.is_symlink():
                raise StorageError(f"Collegamento simbolico rifiutato nello storage: {cursor}")
            if cursor.exists() and cursor.stat().st_dev != self.mount.stat().st_dev:
                raise StorageError("Lo storage attraversa un altro volume.")
        return path

    def path(self, relative):
        return self.safe(self.root / relative)

    def prepare(self):
        self.guard(min_free=512 * 1024**2)
        for name in [
            "models",
            "cache/huggingface/hub",
            "cache/huggingface/xet",
            "cache/huggingface/assets",
            "cache/torch",
            "cache/inductor",
            "cache/triton",
            "cache/mlx",
            "cache/ollama",
            "cache/xdg",
            "tmp",
            "data",
            "thumbnails",
            "benchmarks",
            "logs",
            "cache/pip",
        ]:
            self.path(name).mkdir(parents=True, exist_ok=True)

    def activate(self, online=False):
        self.prepare()
        variables = {
            "HF_HOME": "cache/huggingface",
            "HF_HUB_CACHE": "cache/huggingface/hub",
            "HUGGINGFACE_HUB_CACHE": "cache/huggingface/hub",
            "HF_ASSETS_CACHE": "cache/huggingface/assets",
            "HF_XET_CACHE": "cache/huggingface/xet",
            "XDG_CACHE_HOME": "cache/xdg",
            "TORCH_HOME": "cache/torch",
            "TORCHINDUCTOR_CACHE_DIR": "cache/inductor",
            "TRITON_CACHE_DIR": "cache/triton",
            "MLX_CACHE_DIR": "cache/mlx",
            "OLLAMA_MODELS": "cache/ollama",
            "TMPDIR": "tmp",
            "TMP": "tmp",
            "TEMP": "tmp",
            "PIP_CACHE_DIR": "cache/pip",
        }
        for key, value in variables.items():
            os.environ[key] = str(self.path(value))
        # Clear inherited legacy overrides rather than allowing them to redirect weights.
        os.environ.pop("TRANSFORMERS_CACHE", None)
        os.environ.pop("PYTORCH_TRANSFORMERS_CACHE", None)
        os.environ.pop("PYTORCH_PRETRAINED_BERT_CACHE", None)
        os.environ.update(
            HF_HUB_OFFLINE="0" if online else "1",
            TRANSFORMERS_OFFLINE="0" if online else "1",
            HF_HUB_DISABLE_TELEMETRY="1",
            HF_HUB_DISABLE_XET="1",
            DO_NOT_TRACK="1",
            TOKENIZERS_PARALLELISM="false",
            PYTORCH_ENABLE_MPS_FALLBACK="0",
        )
        tempfile.tempdir = str(self.path("tmp"))

    @property
    def model_dir(self):
        return self.path(f"models/siglip2-base-patch16-224/{self.config['model_revision']}")

    @property
    def model_key(self):
        return f"{MODEL_ID}@{self.config['model_revision']}:rgb-exif-fixres224-lower64-v1"


def save_config(path, config):
    """Atomic replacement: an interrupted write never leaves a truncated configuration."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(
        "w", dir=path.parent, prefix=path.name + ".", suffix=".tmp", delete=False
    ) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(config, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    temporary.replace(path)


def configure(volume, config_path=DEFAULT_CONFIG):
    volume = Path(volume).resolve(strict=True)
    info = disk_info(volume)
    uuid = info.get("VolumeUUID", "")
    if not uuid or Path(info.get("MountPoint", "")) != volume or not os.path.ismount(volume):
        raise StorageError("Indica il punto di montaggio effettivo del volume esterno.")
    validate_identity(info, uuid)
    path = Path(config_path)
    if path.exists():
        raise StorageError("Configurazione già presente: non viene sovrascritta automaticamente.")
    config = {
        "schema": 1,
        "volume_uuid": uuid,
        "mount_hint": str(volume),
        "model_id": MODEL_ID,
        "model_revision": MODEL_REVISION,
        "device": "mps",
        "sample_limit": 50,
        "port": 8787,
    }
    save_config(path, config)
    storage = Storage(path)
    storage.activate()
    return storage
