import hashlib
import os

import numpy as np
import pytest
from conftest import TestEncoder
from PIL import Image

from photomind.catalog import Catalog, candidates, image_read
from photomind.storage import StorageError


def hashes(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()}


def test_incremental_persistent_and_read_only(storage, images):
    before = hashes(images)
    encoder = TestEncoder()
    catalog = Catalog(storage)
    first = catalog.index(images, encoder)
    assert first["indexed"] == 3 and encoder.calls == 3
    second = Catalog(storage).index(images, encoder)
    assert second["indexed"] == 0 and second["unchanged"] == 3 and encoder.calls == 3
    assert hashes(images) == before
    assert len(Catalog(storage).gallery()) == 3
    # Content changes with old timestamps are still noticed.
    p = images / "red.jpg"
    stat = p.stat()
    Image.new("RGB", (80, 60), (200, 10, 10)).save(p)
    os.utime(p, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    assert catalog.index(images, encoder)["indexed"] == 1


def test_search_similar_and_missing_sources(storage, images):
    catalog = Catalog(storage)
    catalog.index(images, TestEncoder())
    results = catalog.search(np.array([1, 0, 0], dtype=np.float32))
    assert results[0]["name"] == "red.jpg"
    assert results[0]["score"] > 0.99
    assert results[0]["id"] not in [r["id"] for r in catalog.similar(results[0]["id"])]
    (images / "red.jpg").unlink()
    assert "red.jpg" not in [r["name"] for r in catalog.gallery()]


def test_limits_corruption_symlinks_and_model_version(storage, images):
    (images / "broken.jpg").write_bytes(b"not an image")
    (images / "linked.jpg").symlink_to(images / "red.jpg")
    root, files = candidates(images, 200)
    assert len(files) == 4
    catalog = Catalog(storage)
    metrics = catalog.index(images, TestEncoder())
    assert metrics["indexed"] == 3 and len(metrics["errors"]) == 1
    with pytest.raises(ValueError):
        catalog.index(images, TestEncoder(), limit=0)
    storage.model_key = "different-model"
    with pytest.raises(RuntimeError, match="altro modello"):
        Catalog(storage)


def test_exif_orientation(images):
    exif = Image.Exif()
    exif[274] = 6
    p = images / "oriented.jpg"
    Image.new("RGB", (100, 50), "white").save(p, exif=exif)
    image, _, _ = image_read(p)
    assert image.size == (50, 100)
    image.close()


def test_disconnection_stops_operations(storage, images):
    catalog = Catalog(storage)
    storage.available = False
    with pytest.raises(StorageError):
        catalog.gallery()
    with pytest.raises(StorageError):
        catalog.index(images, TestEncoder())


def test_text_cutoff_can_return_some_or_no_images(storage, images):
    from photomind.catalog import Relevance

    catalog = Catalog(storage)
    catalog.index(images, TestEncoder())
    with catalog.connect() as db:
        # Preset unit vectors so each cosine against the first axis is known.
        for name, score in [("red.jpg", 0.1664), ("green.jpg", 0.15845), ("blue.jpg", 0.11362)]:
            vector = np.array([score, np.sqrt(1 - score**2), 0], dtype="<f4")
            db.execute("UPDATE photos SET embedding=? WHERE path=?", (vector.tobytes(), str(images / name)))
    query = np.array([1.0, 0.0, 0.0], dtype="float32")
    assert [r["name"] for r in catalog.search(query)] == ["red.jpg", "green.jpg"]
    assert len(catalog.search(query, relevance=Relevance.broad)) == 3
    assert catalog.search(np.array([0.0, 0.0, 1.0], dtype="float32")) == []
    assert len(catalog.similar(catalog.search(query)[0]["id"])) == 2
