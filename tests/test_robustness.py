"""Regression tests for the 0.4.1 review: decoding limits, colour profiles, codecs,
incremental indexing, moved photos, clean-up and the cost of storage guards."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from conftest import TestEncoder
from fastapi.testclient import TestClient
from PIL import Image

from photomind import storage as storage_module
from photomind.catalog import Catalog, candidates, image_read
from photomind.server import create_app

REPO = Path(__file__).resolve().parents[1]
ADOBE_RGB = Path("/System/Library/ColorSync/Profiles/AdobeRGB1998.icc")


def wait(client):
    for _ in range(300):
        job = client.get("/api/status").json()["job"]
        if job["state"] != "running":
            return job
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_oversized_image_is_skipped_not_fatal(storage, images, monkeypatch):
    big = images / "panorama.png"
    Image.new("RGB", (400, 300), (10, 20, 30)).save(big)
    # 400x300 exceeds twice this limit, so Pillow raises DecompressionBombError for it only.
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 50_000)
    metrics = Catalog(storage).index(images, TestEncoder())
    assert metrics["indexed"] == 3
    assert [Path(e["file"]).name for e in metrics["errors"]] == ["panorama.png"]


def test_capture_survives_oversized_original(storage, images, monkeypatch):
    catalog = Catalog(storage)
    catalog.index(images, TestEncoder())
    client = TestClient(create_app(storage, TestEncoder), base_url="http://127.0.0.1")
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    response = client.get("/api/studio/capture/1")
    assert response.status_code == 200 and response.json()["date"] == ""


def test_heic_readable_by_any_first_reader(tmp_path):
    from pillow_heif import from_pillow

    path = tmp_path / "phone.heic"
    from_pillow(Image.new("RGB", (64, 48), (200, 30, 30))).save(str(path))
    # A fresh process whose first reader is the Studio date reader, not image_read.
    script = "import sys;from photomind.imaging import open_image;im=open_image(sys.argv[1]);print(im.size)"
    out = subprocess.run([sys.executable, "-c", script, str(path)], cwd=REPO, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "(64, 48)"


@pytest.mark.skipif(not ADOBE_RGB.is_file(), reason="AdobeRGB profile not installed")
def test_wide_gamut_original_converted_to_srgb(images):
    path = images / "adobe.jpg"
    # The same numbers mean a more saturated colour in Adobe RGB than in sRGB.
    Image.new("RGB", (40, 30), (90, 160, 70)).save(path, icc_profile=ADOBE_RGB.read_bytes())
    image, _, _ = image_read(path)
    assert image.info["photomind_converted"] is True
    r, g, b = image.getpixel((5, 5))
    assert g > 160 and r < 90  # greener, more saturated once expressed in sRGB
    plain, _, _ = image_read(images / "green.jpg")
    assert plain.info["photomind_converted"] is False


@pytest.mark.skipif(not ADOBE_RGB.is_file(), reason="AdobeRGB profile not installed")
def test_old_wide_gamut_rows_are_reencoded_once(storage, images):
    path = images / "adobe.jpg"
    Image.new("RGB", (40, 30), (0, 255, 0)).save(path, icc_profile=ADOBE_RGB.read_bytes())
    catalog, encoder = Catalog(storage), TestEncoder()
    catalog.index(images, encoder)
    with catalog.connect() as db:
        db.execute("UPDATE photos SET pipeline='rgb-v1'")
    second = catalog.index(images, encoder)
    # Only the tagged wide-gamut photo is re-encoded; sRGB rows are just marked current.
    assert second["indexed"] == 1 and second["unchanged"] == 3
    assert catalog.index(images, encoder)["indexed"] == 0


def test_large_folder_advances_beyond_limit(storage, tmp_path):
    folder = tmp_path / "many"
    folder.mkdir()
    for i in range(7):
        Image.new("RGB", (20, 20), (i * 30, 0, 0)).save(folder / f"{i:02}.jpg")
    catalog, encoder = Catalog(storage), TestEncoder()
    first = catalog.index(folder, encoder, limit=3)
    assert first["indexed"] == 3 and first["remaining_in_folder"] == 4
    second = catalog.index(folder, encoder, limit=3)
    assert second["indexed"] == 3 and second["remaining_in_folder"] == 1
    third = catalog.index(folder, encoder, limit=3)
    assert third["indexed"] == 1 and third["remaining_in_folder"] == 0
    assert len(catalog.gallery()) == 7
    # Once everything is known, a modified file is chosen before settled ones.
    target = folder / "06.jpg"
    Image.new("RGB", (20, 20), (1, 2, 3)).save(target)
    _, files = candidates(folder, 1, catalog.known())
    assert files == [target]


def test_moved_photo_keeps_its_id(storage, images, tmp_path):
    catalog = Catalog(storage)
    catalog.index(images, TestEncoder())
    before = {r["name"]: r["id"] for r in catalog.gallery()}
    renamed = images / "rosso-rinominato.jpg"
    (images / "red.jpg").rename(renamed)
    metrics = catalog.index(images, TestEncoder())
    assert metrics["relinked"] == 1 and metrics["indexed"] == 0
    after = {r["name"]: r["id"] for r in catalog.gallery()}
    assert after["rosso-rinominato.jpg"] == before["red.jpg"]
    assert len(after) == 3


def test_prune_forgets_deleted_but_keeps_offline_and_projects(storage, images, tmp_path):
    other = tmp_path / "disco-esterno"
    other.mkdir()
    Image.new("RGB", (30, 30), (1, 1, 1)).save(other / "remote.jpg")
    catalog = Catalog(storage)
    catalog.index(images, TestEncoder())
    catalog.index(other, TestEncoder())
    ids = {r["name"]: r["id"] for r in catalog.gallery()}
    (images / "red.jpg").unlink()
    (images / "green.jpg").unlink()
    (other / "remote.jpg").unlink()
    other.rmdir()  # the "disk" holding remote.jpg is now unplugged
    orphan = storage.root / "thumbnails" / ("0" * 64 + ".jpg")
    orphan.write_bytes(b"x")
    report = catalog.prune(keep={ids["green.jpg"]})
    assert report["removed"] == [ids["red.jpg"]]
    assert report["kept_for_projects"] == 1 and report["offline_sources"] == 1
    assert not orphan.exists()
    remaining = {r["path"] for r in catalog.rows()}
    assert str(images / "green.jpg") in remaining and str(other / "remote.jpg") in remaining


def test_maintenance_endpoint_and_studio_cleanup(storage, images):
    catalog = Catalog(storage)
    catalog.index(images, TestEncoder())
    client = TestClient(create_app(storage, TestEncoder), base_url="http://127.0.0.1")
    client.headers["X-PhotoMind-Token"] = client.get("/api/status").json()["token"]
    media = storage.root / "studio" / "media"
    old_file, kept_file = media / ("a" * 32 + ".jpg"), media / ("b" * 32 + ".jpg")
    for file in (old_file, kept_file):
        file.write_bytes(b"x")
        os.utime(file, (time.time() - 3 * 86400,) * 2)
    project = {"name": "Parete", "wall": {"background": "b" * 32}}
    assert client.post("/api/studio/projects", json=project).status_code == 200
    report = client.post("/api/maintenance/prune").json()
    assert report["studio"]["media"] == 1
    assert not old_file.exists() and kept_file.exists()


def test_index_job_prepares_studio_caches(storage, images):
    client = TestClient(create_app(storage, TestEncoder), base_url="http://127.0.0.1")
    token = client.get("/api/status").json()["token"]
    response = client.post("/api/index", json={"folder": str(images)}, headers={"X-PhotoMind-Token": token})
    assert response.status_code == 200
    job = wait(client)
    assert job["state"] == "complete" and job["report"]["studio"] == {"photos": 3, "failures": 0}
    import sqlite3

    with sqlite3.connect(storage.root / "data" / "studio.sqlite3") as db:
        kinds = {row[0].split(":")[0] for row in db.execute("SELECT kind FROM cache")}
    assert {"sift1050-v1", "srgb-icc-hist16-v1", "regions-v1", "date-original-v1"} <= kinds


def test_search_uses_cached_matrix_until_database_changes(storage, images, monkeypatch):
    catalog = Catalog(storage)
    catalog.index(images, TestEncoder())
    calls = {"n": 0}
    original = catalog.rows

    def counted():
        calls["n"] += 1
        return original()

    monkeypatch.setattr(catalog, "rows", counted)
    query = np.array([1, 0, 0], dtype=np.float32)
    catalog.search(query)
    catalog.search(query)
    catalog.gallery()
    assert calls["n"] == 1
    catalog.index(images, TestEncoder())
    catalog.search(query)
    assert calls["n"] == 2  # rebuilt once after the index changed the database


def test_identity_check_is_cached_but_never_skipped_on_device_change(tmp_path, monkeypatch):
    store = storage_module.Storage.__new__(storage_module.Storage)
    store.mount = tmp_path
    store.root = tmp_path / "PhotoMind"
    store.uuid = "U"
    calls = {"n": 0}

    def fake_info(path):
        calls["n"] += 1
        return {
            "VolumeUUID": "U",
            "Internal": False,
            "MountPoint": str(tmp_path),
            "FilesystemType": "apfs",
            "WritableVolume": True,
        }

    monkeypatch.setattr(storage_module, "disk_info", fake_info)
    monkeypatch.setattr(storage_module.os.path, "ismount", lambda p: True)
    monkeypatch.setattr(storage_module.Path, "stat", _fake_stat(tmp_path, device=12345))
    for _ in range(20):
        store.guard()
    assert calls["n"] == 1
    store._verified = (99999, store._verified[1])  # a remount gives a different device number
    store.guard()
    assert calls["n"] == 2
    store._verified = (12345, time.monotonic() - storage_module.IDENTITY_TTL - 1)
    store.guard()
    assert calls["n"] == 3


def _fake_stat(mount, device):
    real = Path.stat

    def stat(self, *args, **kwargs):
        result = real(self, *args, **kwargs)
        if self == mount:
            values = list(result)
            values[2] = device  # st_dev
            return os.stat_result(values)
        if self == Path("/"):
            values = list(result)
            values[2] = 1
            return os.stat_result(values)
        return result

    return stat


def test_config_written_atomically(tmp_path):
    from photomind.storage import save_config

    path = tmp_path / "config.local.json"
    save_config(path, {"a": 1})
    save_config(path, {"a": 2, "testo": "è"})
    assert json.loads(path.read_text()) == {"a": 2, "testo": "è"}
    assert [p.name for p in tmp_path.iterdir()] == ["config.local.json"]
