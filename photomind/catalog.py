import hashlib
import io
import json
import os
import resource
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from enum import Enum


class Relevance(str, Enum):
    broad = "ampia"
    balanced = "bilanciata"
    strict = "stretta"


# Calibrated for text-to-image with the fixed SigLIP 2 checkpoint.
# Each pair is (absolute cosine floor, minimum fraction of this query's best score).
TEXT_THRESHOLDS = {
    Relevance.broad: (0.055, 0.60),
    Relevance.balanced: (0.075, 0.75),
    Relevance.strict: (0.085, 0.90),
}

RAW_EXTENSIONS = {".dng", ".nef", ".arw", ".cr2", ".cr3", ".raf", ".orf", ".rw2"}
EXTENSIONS = RAW_EXTENSIONS | {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".heic", ".heif"}


def candidates(folder, limit):
    root = Path(folder).expanduser().resolve(strict=True)
    if not root.is_dir() or root.name.lower().endswith(".photoslibrary"):
        raise ValueError("Scegli una cartella di immagini esportate, non una libreria di Foto.")
    selected = []
    for parent, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and not d.lower().endswith('.photoslibrary')
                         and not (Path(parent) / d).is_symlink())
        for name in sorted(files):
            path = Path(parent) / name
            if not name.startswith('.') and path.suffix.lower() in EXTENSIONS and not path.is_symlink():
                selected.append(path)
                if len(selected) >= limit:
                    return root, selected
    return root, selected


def image_read(path):
    from PIL import Image, ImageOps
    from pillow_heif import register_heif_opener
    register_heif_opener()
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        if before.st_size > 256 * 1024**2:
            raise ValueError("Immagine oltre il limite MVP di 256 MB.")
        content = handle.read()
        after = os.fstat(handle.fileno())
    if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
        raise ValueError("Il file è cambiato durante la lettura; riprovare.")
    digest = hashlib.sha256(content).hexdigest()
    if path.suffix.lower() in RAW_EXTENSIONS:
        import rawpy
        try:
            with rawpy.imread(io.BytesIO(content)) as raw:
                rgb = Image.fromarray(raw.postprocess(use_camera_wb=True, output_bps=8))
        except rawpy.LibRawError as exc:
            raise ValueError(f"RAW non leggibile: {exc}") from exc
        return rgb, digest, before
    with Image.open(io.BytesIO(content)) as original:
        oriented = ImageOps.exif_transpose(original)
        rgb = oriented.convert("RGB")
    return rgb, digest, before


class Catalog:
    def __init__(self, storage):
        self.storage = storage
        storage.guard()
        with self.connect() as db:
            db.executescript('''
              CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS photos(
                id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL, root TEXT NOT NULL,
                sha256 TEXT NOT NULL, size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL,
                width INTEGER NOT NULL, height INTEGER NOT NULL, embedding BLOB NOT NULL,
                thumbnail TEXT NOT NULL, indexed_at TEXT NOT NULL);
            ''')
            current = db.execute("SELECT value FROM meta WHERE key='model_key'").fetchone()
            if current and current[0] != storage.model_key:
                raise RuntimeError("Indice creato con un altro modello: serve una migrazione esplicita.")
            db.execute("INSERT OR IGNORE INTO meta VALUES('model_key', ?)", (storage.model_key,))

    @contextmanager
    def connect(self):
        self.storage.guard()
        db = sqlite3.connect(str(self.storage.path("data/catalog.sqlite3")), timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=DELETE")
        try:
            with db:
                yield db
        finally:
            db.close()

    def rows(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM photos ORDER BY id")]

    @staticmethod
    def public(row, score=None):
        result = {k: row[k] for k in ("id", "path", "width", "height", "sha256")}
        result["name"] = Path(row["path"]).name
        result["thumbnail"] = f"/api/thumbnail/{row['id']}"
        if score is not None:
            result["score"] = round(float(score), 5)
        return result

    def gallery(self):
        return [self.public(row) for row in self.rows() if Path(row["path"]).is_file()]

    def thumbnail(self, ident):
        with self.connect() as db:
            row = db.execute("SELECT thumbnail FROM photos WHERE id=?", (ident,)).fetchone()
        if row is None:
            raise KeyError(ident)
        path = self.storage.path("thumbnails/" + row[0])
        if not path.is_file():
            raise KeyError(ident)
        return path

    def index(self, folder, encoder, limit=50, progress=None):
        if not 1 <= limit <= 200:
            raise ValueError("Il campione MVP deve contenere da 1 a 200 immagini.")
        root, files = candidates(folder, limit)
        if root == self.storage.root or self.storage.root in root.parents or root in self.storage.root.parents:
            raise ValueError("La cartella sorgente deve essere separata dai dati PhotoMind.")
        if not files:
            raise ValueError("Nessuna immagine supportata nella cartella.")
        start = time.perf_counter()
        metrics = {"source": str(root), "selected": len(files), "indexed": 0, "unchanged": 0,
                   "errors": [], "model_key": self.storage.model_key, "device": encoder.device,
                   "model_load_seconds": encoder.load_seconds, "originals_read_only": True,
                   "started_at": datetime.now(timezone.utc).isoformat()}
        per_image = []
        for n, path in enumerate(files):
            self.storage.guard(min_free=128 * 1024**2)
            tick = time.perf_counter()
            try:
                # Hash even unchanged files: detects content changes with preserved size/mtime.
                image, digest, stat = image_read(path)
                try:
                    with self.connect() as db:
                        old = db.execute("SELECT sha256, thumbnail FROM photos WHERE path=?", (str(path),)).fetchone()
                    if old and old["sha256"] == digest and self.storage.path("thumbnails/" + old["thumbnail"]).is_file():
                        metrics["unchanged"] += 1
                    else:
                        vector = encoder.images([image])[0]
                        width, height = image.size
                        name = hashlib.sha256(str(path).encode()).hexdigest() + ".jpg"
                        image.thumbnail((1400, 1400))
                        self.storage.guard()
                        target = self.storage.path("thumbnails/" + name)
                        tmp = self.storage.path("thumbnails/" + name + ".tmp")
                        image.save(tmp, format="JPEG", quality=86)
                        tmp.replace(target)
                        with self.connect() as db:
                            db.execute('''INSERT INTO photos(path,root,sha256,size,mtime_ns,width,height,embedding,thumbnail,indexed_at)
                                VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(path) DO UPDATE SET
                                root=excluded.root,sha256=excluded.sha256,size=excluded.size,mtime_ns=excluded.mtime_ns,
                                width=excluded.width,height=excluded.height,embedding=excluded.embedding,
                                thumbnail=excluded.thumbnail,indexed_at=excluded.indexed_at''',
                                (str(path),str(root),digest,stat.st_size,stat.st_mtime_ns,width,height,
                                 vector.astype("<f4").tobytes(),name,datetime.now(timezone.utc).isoformat()))
                        metrics["indexed"] += 1
                finally:
                    image.close()
            except (OSError, ValueError, SyntaxError) as exc:
                metrics["errors"].append({"file": str(path), "error": str(exc)})
            per_image.append(time.perf_counter() - tick)
            if progress:
                progress({"done": n + 1, "total": len(files), "current": path.name,
                          "indexed": metrics["indexed"], "unchanged": metrics["unchanged"],
                          "error_count": len(metrics["errors"])})
        import numpy as np
        import psutil
        metrics.update(seconds=time.perf_counter() - start, rss_mb=psutil.Process().memory_info().rss / 1024**2,
                       peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2,
                       image_median_seconds=float(np.median(per_image)), image_p95_seconds=float(np.percentile(per_image,95)))
        metrics["processed_per_second"] = len(files) / metrics["seconds"]
        metrics["gpu_allocated_mb"] = encoder.torch.mps.current_allocated_memory() / 1024**2 if hasattr(encoder,"torch") else None
        self.storage.guard()
        target = self.storage.path("benchmarks/index-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f") + ".json")
        target.write_text(json.dumps(metrics, indent=2, ensure_ascii=False))
        return metrics

    def search(self, vector, limit=24, *, relevance=Relevance.balanced):
        return self._rank(vector, limit, threshold=TEXT_THRESHOLDS[relevance])

    def _rank(self, vector, limit, *, threshold=None, exclude_id=None):
        import numpy as np
        rows = [r for r in self.rows() if r["id"] != exclude_id and Path(r["path"]).is_file()]
        if not rows:
            return []
        matrix = np.stack([np.frombuffer(r["embedding"], dtype="<f4") for r in rows])
        if matrix.shape[1] != len(vector):
            raise RuntimeError("Dimensione dell'indice incompatibile con il modello.")
        scores = matrix @ vector
        order = np.argsort(-scores, kind="stable")
        if threshold is not None:
            floor, fraction_of_best = threshold
            cutoff = max(floor, fraction_of_best * float(scores[order[0]]))
            order = order[scores[order] >= cutoff]
        return [self.public(rows[i], scores[i]) for i in order[:limit]]

    def similar(self, ident, limit=24):
        import numpy as np
        with self.connect() as db:
            row = db.execute("SELECT embedding FROM photos WHERE id=?", (ident,)).fetchone()
        if row is None:
            raise KeyError(ident)
        return self._rank(np.frombuffer(row[0], dtype="<f4"), limit, exclude_id=ident)
