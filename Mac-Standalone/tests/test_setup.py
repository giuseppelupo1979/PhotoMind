"""Small first-run regression tests. No inference and no downloads."""

import hashlib
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE / "Engine"), str(HERE.parent)]
import native_store as native


class Fixture:
    def __init__(self, tmp):
        self.root = self.mount = tmp
        self.model_dir = tmp / "models"
        self.model_dir.mkdir()
        (tmp / "data").mkdir()

    def activate(self):
        pass

    def guard(self, min_free=0):
        pass

    def path(self, relative):
        return self.root / relative

    def safe(self, path):
        return path


def test_resume_verified_partial(tmp_path):
    store = Fixture(tmp_path)
    file = store.model_dir / "fixture.bin"
    data = b"modello sintetico"
    file.with_suffix(".bin.part").write_bytes(data)
    assets = [(file, len(data), hashlib.sha256(data).hexdigest(), "https://example.invalid/fixture")]
    with (
        patch.object(native, "assets", return_value=assets),
        patch.object(native.subprocess, "Popen", side_effect=AssertionError),
    ):
        assert native.plan(store)["download"] == 0
        native.install(store, lambda _: None)
        assert file.read_bytes() == data and not file.with_suffix(".bin.part").exists()


def test_incomplete_plan_and_failed_download(tmp_path):
    store = Fixture(tmp_path)
    file = store.model_dir / "fixture.bin"
    part = file.with_suffix(".bin.part")
    part.write_bytes(b"abc")
    with patch.object(native, "assets", return_value=[(file, 8, "0" * 64, "https://example.invalid/fixture")]):
        assert native.plan(store)["download"] == 5
        with (
            patch.object(native.subprocess, "Popen", side_effect=OSError("interruzione simulata")),
            pytest.raises(OSError),
        ):
            native.install(store, lambda _: None)
        assert part.read_bytes() == b"abc"
        assert not file.exists() and not (store.model_dir / "photomind-manifest.json").exists()


def test_missing_volume_fails_closed(tmp_path):
    config = {"relative": "PhotoMind", "volume_uuid": "uuid-assente", "mount_hint": str(tmp_path)}
    with (
        patch.object(native, "disk_info", return_value={"VolumeUUID": "diverso", "MountPoint": "/"}),
        pytest.raises(native.StorageError),
    ):
        native.NativeStorage(config, tmp_path / "preferences.json")
    assert not list(tmp_path.iterdir())
