"""Primo avvio. Solo stdlib finché il supporto scelto non è stato verificato."""

import fcntl
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from photomind.engine import file_hash
from photomind.storage import MODEL_ID, MODEL_REVISION, Storage, StorageError, disk_info

BASE = json.loads(Path(__file__).with_name("siglip.json").read_text())
QREPO = "Qwen/Qwen3-VL-8B-Instruct-GGUF"
QREV = "f982a07559d4a2f6c8744d840bf6fccab30eea96"
QFILES = {
    "Qwen3VL-8B-Instruct-Q4_K_M.gguf": (5027784800, "67d1659bfe71b89d50b45a4ad1a9e5b997e5bb16ce5da66a6a6167abd569e9e2"),
    "mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf": (
        752289728,
        "c6ba85508d82f42590e6eb77d5340369ab6fecf107a7561d809523d8aa5f3bfd",
    ),
}


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    temp.replace(path)


def destination(path, tier):
    if tier not in {"base", "plus"}:
        raise StorageError("Scegli Base oppure Plus.")
    selected = Path(path).expanduser().resolve(strict=True)
    if not selected.is_dir():
        raise StorageError("Scegli una cartella.")
    device = subprocess.check_output(["/bin/df", "-P", str(selected)], text=True).splitlines()[-1].split()[0]
    if not device.startswith("/dev/"):
        raise StorageError("Scegli un disco direttamente collegato al Mac.")
    info = disk_info(device)
    mount = Path(info["MountPoint"])
    if (
        info.get("FilesystemType") not in {"apfs", "hfs", "exfat"}
        or not info.get("WritableVolume")
        or not info.get("VolumeUUID")
    ):
        raise StorageError("Serve un volume locale APFS, Mac OS esteso o exFAT scrivibile.")
    physical = selected
    if not selected.is_relative_to(mount) and mount == Path("/System/Volumes/Data"):
        physical = mount / selected.relative_to("/")
    if not physical.is_relative_to(mount) or not os.path.samefile(physical, selected):
        raise StorageError("Impossibile identificare la cartella sul volume.")
    root = physical if physical.name == "PhotoMind" else physical / "PhotoMind"
    if not os.access(root if root.exists() else root.parent, os.W_OK):
        raise StorageError("La destinazione non è scrivibile. Sul disco interno scegli una cartella personale.")
    return {
        "schema": 2,
        "tier": tier,
        "relative": str(root.relative_to(mount)),
        "mount_hint": str(mount),
        "volume_uuid": info["VolumeUUID"],
        "model_id": MODEL_ID,
        "model_revision": MODEL_REVISION,
        "device": "mps",
    }


class NativeStorage(Storage):
    def __init__(self, config, config_path):
        self.config_path = Path(config_path)
        self.config = dict(config)
        self.uuid = config["volume_uuid"]
        relative = Path(config["relative"])
        if relative.is_absolute() or ".." in relative.parts or relative.name != "PhotoMind":
            raise StorageError("Configurazione della cartella non valida.")
        paths = [Path(config["mount_hint"]), Path("/System/Volumes/Data")]
        paths.extend(p for p in Path("/Volumes").iterdir() if not p.is_symlink())
        for mount in dict.fromkeys(paths):
            if not mount.is_dir() or (mount != Path("/System/Volumes/Data") and not mount.is_mount()):
                continue
            try:
                info = disk_info(mount)
            except StorageError:
                continue
            if info.get("VolumeUUID") == self.uuid and Path(info.get("MountPoint", "/")) == mount:
                self.mount = Path(info["MountPoint"])
                self.root = self.mount / relative
                self.guard()
                return
        raise StorageError("Ricollega il disco scelto e premi Riprova.")

    def guard(self, min_free=0):
        if not self.mount.is_dir() or (self.mount != Path("/System/Volumes/Data") and not self.mount.is_mount()):
            self._verified = None
            raise StorageError("Il disco scelto è stato scollegato.")

        def check(info):
            if (
                info.get("VolumeUUID") != self.uuid
                or Path(info.get("MountPoint", "/")) != self.mount
                or not info.get("WritableVolume")
            ):
                raise StorageError("Il disco scelto è assente o in sola lettura.")

        self.confirm_identity(check)
        self.safe(self.root)
        if shutil.disk_usage(self.mount).free < min_free:
            raise StorageError("Spazio insufficiente nella destinazione scelta.")

    @property
    def qdir(self):
        return self.path("models/qwen3-vl-8b/" + QREV)

    def activate(self, online=False):
        super().activate(online)
        for key in ("LLAMA_CACHE", "GGML_CACHE", "XDG_CONFIG_HOME"):
            directory = self.path("cache/native/" + key.lower())
            directory.mkdir(parents=True, exist_ok=True)
            os.environ[key] = str(directory)


def assets(store):
    for name, spec in BASE["files"].items():
        yield (
            store.safe(store.model_dir / name),
            spec["bytes"],
            spec["sha256"],
            f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/{name}",
        )
    if store.config["tier"] == "plus":
        for name, (size, sha) in QFILES.items():
            yield store.safe(store.qdir / name), size, sha, f"https://huggingface.co/{QREPO}/resolve/{QREV}/{name}"


def plan(store):
    needed = 0
    for path, size, _, _ in assets(store):
        if path.is_file() and path.stat().st_size == size:
            continue
        partial = store.safe(path.with_name(path.name + ".part"))
        received = partial.stat().st_size if partial.is_file() else 0
        needed += size - received if 0 <= received <= size else size
    free = shutil.disk_usage(store.mount).free
    return {"folder": str(store.root), "download": needed, "free": free, "enough": free >= needed + 512 * 1024**2}


def install(store, progress):
    store.activate()
    lock = store.path("data/native-setup.lock")
    with lock.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise StorageError("È già in corso una preparazione su questo disco.") from exc
        reserve = 512 * 1024**2
        for path, size, sha, url in assets(store):
            progress("Verifica di " + path.name)
            if path.is_file() and path.stat().st_size == size and file_hash(path) == sha:
                continue
            part = store.safe(path.with_name(path.name + ".part"))
            if part.exists() and part.stat().st_size >= size:
                if part.stat().st_size == size and file_hash(part) == sha:
                    part.replace(path)
                    continue
                part.unlink()
            partial = part.stat().st_size if part.exists() else 0
            store.guard(min_free=size - partial + reserve)
            path.parent.mkdir(parents=True, exist_ok=True)
            # curl writes and resumes directly inside the selected model directory.
            args = [
                "/usr/bin/curl",
                "-q",
                "--fail",
                "--location",
                "--proto",
                "=https",
                "--proto-redir",
                "=https",
                "--silent",
                "--show-error",
                "--retry",
                "3",
                "--connect-timeout",
                "20",
                "--speed-limit",
                "1024",
                "--speed-time",
                "120",
                "--continue-at",
                "-",
                "--output",
                str(part),
                url,
            ]
            with subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True) as proc:
                try:
                    while proc.poll() is None:
                        store.guard()
                        amount = part.stat().st_size if part.exists() else 0
                        progress(f"{path.name} · {amount / 1e9:.2f} di {size / 1e9:.2f} GB")
                        time.sleep(1)
                    if proc.returncode:
                        raise StorageError(
                            "Download interrotto. Verifica la connessione e riprova. " + proc.stderr.read()[-220:]
                        )
                finally:
                    if proc.poll() is None:
                        proc.terminate()
            store.guard()
            if part.stat().st_size != size or file_hash(part) != sha:
                part.unlink(missing_ok=True)
                raise StorageError("Il file scaricato non supera la verifica. Ripeti la preparazione.")
            part.replace(path)
        atomic_json(store.safe(store.model_dir / "photomind-manifest.json"), BASE)
