from pathlib import Path

import numpy as np
import pytest
from PIL import Image


class TestStorage:
    """Storage substitute for tests: never creates or downloads model files."""

    __test__ = False
    model_key = "unit-test-encoder-v1"

    def __init__(self, path):
        self.root = path / "store"
        self.root.mkdir()
        for folder in ["data", "thumbnails", "benchmarks"]:
            (self.root / folder).mkdir()
        self.model_dir = self.root / "models"
        self.config = {}
        self.config_path = path / "test-config.json"
        self.config_path.write_text("{}")
        self.available = True

    def guard(self, min_free=0):
        from photomind.storage import StorageError

        if not self.available:
            raise StorageError("P3 non disponibile")

    def path(self, relative):
        self.guard()
        result = self.root / relative
        assert result.resolve().is_relative_to(self.root.resolve())
        return result

    def safe(self, path):
        assert Path(path).resolve().is_relative_to(self.root.resolve())
        return Path(path)

    def activate(self, online=False):
        self.guard()


class TestEncoder:
    __test__ = False
    device = "test"
    load_seconds = 0

    def __init__(self, *args):
        self.calls = 0

    def images(self, images):
        self.calls += 1
        values = np.array([np.asarray(i).mean(axis=(0, 1)) for i in images], dtype=np.float32)
        return values / np.linalg.norm(values, axis=1, keepdims=True)

    def text(self, query):
        return np.array([1.0, 0.0, 0.0], dtype=np.float32)


@pytest.fixture
def storage(tmp_path):
    return TestStorage(tmp_path)


@pytest.fixture
def images(tmp_path):
    folder = tmp_path / "originals"
    folder.mkdir()
    for name, color in [("red.jpg", (255, 0, 0)), ("green.jpg", (0, 255, 0)), ("blue.jpg", (0, 0, 255))]:
        Image.new("RGB", (80, 60), color).save(folder / name)
    return folder
