import json
import os
from pathlib import Path

import pytest

from photomind.storage import Storage, StorageError, validate_identity


def test_wrong_or_internal_volume_rejected():
    good = {
        "VolumeUUID": "wanted",
        "Internal": False,
        "MountPoint": "/Volumes/test",
        "FilesystemType": "apfs",
        "WritableVolume": True,
    }
    validate_identity(good, "wanted")
    for changes in [
        {"VolumeUUID": "wrong"},
        {"Internal": True},
        {"MountPoint": ""},
        {"FilesystemType": "exfat"},
        {"WritableVolume": False},
    ]:
        with pytest.raises(StorageError):
            validate_identity({**good, **changes}, "wanted")


def test_missing_volume_never_creates_directory(tmp_path):
    config = tmp_path / "config.json"
    mount = tmp_path / "missing-volume"
    config.write_text(json.dumps({"volume_uuid": "not-present", "mount_hint": str(mount)}))
    with pytest.raises(StorageError, match="P3 non disponibile"):
        Storage(config)
    assert not mount.exists()


def test_redirect_outside_volume_is_rejected(tmp_path):
    storage = Storage.__new__(Storage)
    storage.mount = tmp_path / "volume"
    storage.mount.mkdir()
    outside = tmp_path / "internal"
    outside.mkdir()
    (storage.mount / "cache").symlink_to(outside, target_is_directory=True)
    with pytest.raises(StorageError, match="simbolico"):
        storage.safe(storage.mount / "cache" / "model.bin")
    with pytest.raises(StorageError):
        storage.safe(outside / "weights")
    with pytest.raises(StorageError):
        storage.safe(storage.mount / ".." / "weights")


def test_env_overrides_unsafe_inherited_cache(tmp_path, monkeypatch):
    storage = Storage.__new__(Storage)
    storage.mount = tmp_path
    storage.root = tmp_path / "PhotoMind"
    monkeypatch.setattr(storage, "prepare", lambda: None)
    monkeypatch.setenv("HF_HOME", "/wrong/internal/cache")
    monkeypatch.setenv("TRANSFORMERS_CACHE", "/wrong/legacy")
    import tempfile

    previous = tempfile.tempdir
    # Restore process environment after checking actual activation.
    with monkeypatch.context() as m:
        for key in [
            "HF_HOME",
            "HF_HUB_CACHE",
            "HUGGINGFACE_HUB_CACHE",
            "HF_ASSETS_CACHE",
            "HF_XET_CACHE",
            "XDG_CACHE_HOME",
            "TORCH_HOME",
            "TORCHINDUCTOR_CACHE_DIR",
            "TRITON_CACHE_DIR",
            "MLX_CACHE_DIR",
            "OLLAMA_MODELS",
            "TMPDIR",
            "TMP",
            "TEMP",
            "PIP_CACHE_DIR",
            "HF_HUB_OFFLINE",
            "TRANSFORMERS_OFFLINE",
            "HF_HUB_DISABLE_TELEMETRY",
            "HF_HUB_DISABLE_XET",
            "DO_NOT_TRACK",
            "TOKENIZERS_PARALLELISM",
            "PYTORCH_ENABLE_MPS_FALLBACK",
        ]:
            m.setenv(key, os.environ.get(key, ""))
        storage.activate()
        assert Path(os.environ["HF_HOME"]).is_relative_to(storage.root)
        assert os.environ["HF_HUB_OFFLINE"] == "1"
        assert os.environ["TRANSFORMERS_OFFLINE"] == "1"
        assert "TRANSFORMERS_CACHE" not in os.environ
        for key in ["TORCH_HOME", "HF_XET_CACHE", "TMPDIR", "XDG_CACHE_HOME", "MLX_CACHE_DIR"]:
            assert Path(os.environ[key]).is_relative_to(storage.root)
    tempfile.tempdir = previous


def test_missing_weights_fail_without_download(storage):
    from photomind.engine import verify_model

    with pytest.raises(StorageError, match="non installato"):
        # Test fixture only needs safe path passthrough here.
        storage.safe = lambda p: p
        verify_model(storage)
