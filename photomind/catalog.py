import hashlib
import io
import json
import os
import resource
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from .imaging import IMAGE_ERRORS, open_image, to_srgb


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
# Pixel pipeline of thumbnails and embeddings. v2 converts tagged wide-gamut originals to sRGB.
PIPELINE = "srgb-v2"


def scan(folder):
    """All supported files under folder, in stable order, without following links."""
    root = Path(folder).expanduser().resolve(strict=True)
    if not root.is_dir() or root.name.lower().endswith(".photoslibrary"):
        raise ValueError("Scegli una cartella di immagini esportate, non una libreria di Foto.")
    found = []
    for parent, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(
            d
            for d in dirs
            if not d.startswith(".")
            and not d.lower().endswith(".photoslibrary")
            and not (Path(parent) / d).is_symlink()
        )
        for name in sorted(files):
            path = Path(parent) / name
            if not name.startswith(".") and path.suffix.lower() in EXTENSIONS and not path.is_symlink():
                found.append(path)
    return root, found


def candidates(folder, limit, known=None):
    """Choose up to `limit` files. New files first, then modified ones, then a re-check of the rest.

    Repeated runs on a folder larger than the limit therefore advance through the whole folder
    instead of re-reading its first files forever.
    """
    root, found = scan(folder)
    if not known:
        return root, found[:limit]
    fresh, modified, settled = [], [], []
    for path in found:
        previous = known.get(str(path))
        if previous is None:
            fresh.append(path)
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        (modified if (stat.st_size, stat.st_mtime_ns) != previous else settled).append(path)
    return root, (fresh + modified + settled)[:limit]


def image_read(path):
    """Read an original once, read-only. Returns (sRGB image, sha256, stat)."""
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
    if Path(path).suffix.lower() in RAW_EXTENSIONS:
        import rawpy
        from PIL import Image

        try:
            with rawpy.imread(io.BytesIO(content)) as raw:
                rgb = Image.fromarray(raw.postprocess(use_camera_wb=True, output_bps=8))
        except rawpy.LibRawError as exc:
            raise ValueError(f"RAW non leggibile: {exc}") from exc
        # LibRaw's default output space is sRGB.
        rgb.info["photomind_converted"] = False
        return rgb, digest, before
    with open_image(content) as original:
        rgb, converted = to_srgb(original)
    rgb.info["photomind_converted"] = converted
    return rgb, digest, before


class Catalog:
    def __init__(self, storage):
        self.storage = storage
        self._lock = threading.Lock()
        self._generation = 0
        self._snapshot_cache = None
        storage.guard()
        with self.connect() as db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS photos(
                id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL, root TEXT NOT NULL,
                sha256 TEXT NOT NULL, size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL,
                width INTEGER NOT NULL, height INTEGER NOT NULL, embedding BLOB NOT NULL,
                thumbnail TEXT NOT NULL, indexed_at TEXT NOT NULL);
            """)
            current = db.execute("SELECT value FROM meta WHERE key='model_key'").fetchone()
            if current and current[0] != storage.model_key:
                raise RuntimeError("Indice creato con un altro modello: serve una migrazione esplicita.")
            db.execute("INSERT OR IGNORE INTO meta VALUES('model_key', ?)", (storage.model_key,))
            columns = {row[1] for row in db.execute("PRAGMA table_info(photos)")}
            if "pipeline" not in columns:
                # Older rows keep working. Wide-gamut ones are re-encoded at the next indexing.
                db.execute("ALTER TABLE photos ADD COLUMN pipeline TEXT NOT NULL DEFAULT 'rgb-v1'")
            db.execute("CREATE INDEX IF NOT EXISTS photos_sha256 ON photos(sha256)")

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

    def invalidate(self):
        with self._lock:
            self._generation += 1
            self._snapshot_cache = None

    def rows(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM photos ORDER BY id")]

    def _all(self):
        """Every row and the embedding matrix, kept in memory until the database file changes."""
        import numpy as np

        self.storage.guard()
        stat = self.storage.path("data/catalog.sqlite3").stat()
        key = (stat.st_mtime_ns, stat.st_size, self._generation)
        with self._lock:
            cached = self._snapshot_cache
            if cached and cached[0] == key:
                return cached[1]
        rows = self.rows()
        matrix = (
            np.stack([np.frombuffer(r["embedding"], dtype="<f4") for r in rows])
            if rows
            else np.zeros((0, 0), np.float32)
        )
        with self._lock:
            self._snapshot_cache = (key, (rows, matrix))
        return rows, matrix

    def snapshot(self):
        """All rows, the embedding matrix and a mask of the originals that exist right now."""
        import numpy as np

        rows, matrix = self._all()
        # A stat per photo is cheap; it keeps deleted or unplugged originals out immediately.
        present = np.fromiter((os.path.isfile(r["path"]) for r in rows), bool, len(rows))
        return rows, matrix, present

    def available(self):
        """Rows whose originals exist, keyed by id. Callers must not mutate them."""
        rows, _, present = self.snapshot()
        return {r["id"]: r for r, ok in zip(rows, present, strict=True) if ok}

    @staticmethod
    def public(row, score=None):
        result = {k: row[k] for k in ("id", "path", "width", "height", "sha256")}
        result["name"] = Path(row["path"]).name
        result["thumbnail"] = f"/api/thumbnail/{row['id']}"
        if score is not None:
            result["score"] = round(float(score), 5)
        return result

    def gallery(self):
        rows, _, present = self.snapshot()
        return [self.public(row) for row, ok in zip(rows, present, strict=True) if ok]

    def thumbnail(self, ident):
        with self.connect() as db:
            row = db.execute("SELECT thumbnail FROM photos WHERE id=?", (ident,)).fetchone()
        if row is None:
            raise KeyError(ident)
        path = self.storage.path("thumbnails/" + row[0])
        if not path.is_file():
            raise KeyError(ident)
        return path

    def known(self):
        with self.connect() as db:
            return {r["path"]: (r["size"], r["mtime_ns"]) for r in db.execute("SELECT path,size,mtime_ns FROM photos")}

    def _relink(self, db, path, root, digest):
        """A missing original whose exact bytes reappear elsewhere keeps its id, projects and reviews."""
        for moved in db.execute("SELECT * FROM photos WHERE sha256=? ORDER BY id", (digest,)).fetchall():
            if not os.path.exists(moved["path"]):
                db.execute("UPDATE photos SET path=?, root=? WHERE id=?", (str(path), str(root), moved["id"]))
                return db.execute("SELECT * FROM photos WHERE id=?", (moved["id"],)).fetchone()
        return None

    def index(self, folder, encoder, limit=50, progress=None):
        if not 1 <= limit <= 200:
            raise ValueError("Il campione MVP deve contenere da 1 a 200 immagini.")
        root, files = candidates(folder, limit, self.known())
        if root == self.storage.root or self.storage.root in root.parents or root in self.storage.root.parents:
            raise ValueError("La cartella sorgente deve essere separata dai dati PhotoMind.")
        if not files:
            raise ValueError("Nessuna immagine supportata nella cartella.")
        total = len(scan(root)[1])
        start = time.perf_counter()
        metrics = {
            "source": str(root),
            "selected": len(files),
            "supported_in_folder": total,
            "indexed": 0,
            "unchanged": 0,
            "relinked": 0,
            "errors": [],
            "model_key": self.storage.model_key,
            "device": encoder.device,
            "model_load_seconds": encoder.load_seconds,
            "originals_read_only": True,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
        per_image = []
        try:
            for n, path in enumerate(files):
                self.storage.guard(min_free=128 * 1024**2)
                tick = time.perf_counter()
                try:
                    self._index_one(path, root, encoder, metrics)
                except IMAGE_ERRORS as exc:
                    metrics["errors"].append({"file": str(path), "error": str(exc) or type(exc).__name__})
                per_image.append(time.perf_counter() - tick)
                if progress:
                    progress(
                        {
                            "done": n + 1,
                            "total": len(files),
                            "current": path.name,
                            "indexed": metrics["indexed"],
                            "unchanged": metrics["unchanged"],
                            "error_count": len(metrics["errors"]),
                        }
                    )
        finally:
            self.invalidate()
        import numpy as np
        import psutil

        metrics.update(
            seconds=time.perf_counter() - start,
            rss_mb=psutil.Process().memory_info().rss / 1024**2,
            peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2,
            image_median_seconds=float(np.median(per_image)),
            image_p95_seconds=float(np.percentile(per_image, 95)),
        )
        metrics["processed_per_second"] = len(files) / metrics["seconds"]
        with self.connect() as db:
            under_root = db.execute(
                "SELECT COUNT(*) FROM photos WHERE path LIKE ? ESCAPE '\\'",
                (str(root).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "/%",),
            ).fetchone()[0]
        metrics["remaining_in_folder"] = max(0, total - under_root)
        metrics["gpu_allocated_mb"] = (
            encoder.torch.mps.current_allocated_memory() / 1024**2 if hasattr(encoder, "torch") else None
        )
        self.storage.guard()
        target = self.storage.path(
            "benchmarks/index-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f") + ".json"
        )
        target.write_text(json.dumps(metrics, indent=2, ensure_ascii=False))
        return metrics

    def _index_one(self, path, root, encoder, metrics):
        # Hash even unchanged files: detects content changes with preserved size/mtime.
        image, digest, stat = image_read(path)
        try:
            converted = image.info.get("photomind_converted", False)
            with self.connect() as db:
                old = db.execute("SELECT * FROM photos WHERE path=?", (str(path),)).fetchone()
                if old is None:
                    old = self._relink(db, path, root, digest)
                    if old is not None:
                        metrics["relinked"] += 1
            fresh = (
                old is not None
                and old["sha256"] == digest
                and self.storage.path("thumbnails/" + old["thumbnail"]).is_file()
                and (old["pipeline"] == PIPELINE or not converted)
            )
            if fresh:
                with self.connect() as db:
                    db.execute(
                        "UPDATE photos SET size=?, mtime_ns=?, pipeline=? WHERE id=?",
                        (stat.st_size, stat.st_mtime_ns, PIPELINE, old["id"]),
                    )
                metrics["unchanged"] += 1
                return
            vector = encoder.images([image])[0]
            width, height = image.size
            name = old["thumbnail"] if old is not None else hashlib.sha256(str(path).encode()).hexdigest() + ".jpg"
            image.thumbnail((1400, 1400))
            self.storage.guard()
            target = self.storage.path("thumbnails/" + name)
            tmp = self.storage.path("thumbnails/" + name + ".tmp")
            image.save(tmp, format="JPEG", quality=86)
            tmp.replace(target)
            with self.connect() as db:
                db.execute(
                    """INSERT INTO photos(path,root,sha256,size,mtime_ns,width,height,embedding,thumbnail,indexed_at,pipeline)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(path) DO UPDATE SET
                    root=excluded.root,sha256=excluded.sha256,size=excluded.size,mtime_ns=excluded.mtime_ns,
                    width=excluded.width,height=excluded.height,embedding=excluded.embedding,
                    thumbnail=excluded.thumbnail,indexed_at=excluded.indexed_at,pipeline=excluded.pipeline""",
                    (
                        str(path),
                        str(root),
                        digest,
                        stat.st_size,
                        stat.st_mtime_ns,
                        width,
                        height,
                        vector.astype("<f4").tobytes(),
                        name,
                        datetime.now(timezone.utc).isoformat(),
                        PIPELINE,
                    ),
                )
            metrics["indexed"] += 1
        finally:
            image.close()

    def prune(self, keep=()):
        """Forget photos whose original was deleted. Never touches originals.

        A row is removed only when its source folder is still reachable but the file is gone,
        so an unplugged photo disk never empties the catalog. Ids in `keep` are preserved.
        """
        keep = set(keep)
        removed, kept, offline = [], 0, 0
        with self.connect() as db:
            for row in db.execute("SELECT id,path,root,thumbnail FROM photos").fetchall():
                if os.path.exists(row["path"]):
                    continue
                if not os.path.isdir(row["root"]):
                    offline += 1
                    continue
                if row["id"] in keep:
                    kept += 1
                    continue
                removed.append(row)
            for row in removed:
                db.execute("DELETE FROM photos WHERE id=?", (row["id"],))
        referenced = {r["thumbnail"] for r in self.rows()}
        deleted_files = 0
        for file in self.storage.path("thumbnails").iterdir():
            stale_temp = file.name.endswith(".tmp") and time.time() - file.stat().st_mtime > 3600
            if file.is_file() and (stale_temp or (file.suffix == ".jpg" and file.name not in referenced)):
                self.storage.safe(file).unlink()
                deleted_files += 1
        self.invalidate()
        return {
            "removed": [r["id"] for r in removed],
            "kept_for_projects": kept,
            "offline_sources": offline,
            "thumbnails_deleted": deleted_files,
        }

    def search(self, vector, limit=24, *, relevance=Relevance.balanced):
        return self._rank(vector, limit, threshold=TEXT_THRESHOLDS[relevance])

    def _rank(self, vector, limit, *, threshold=None, exclude_id=None):
        import numpy as np

        rows, matrix, present = self.snapshot()
        if not present.any():
            return []
        if matrix.shape[1] != len(vector):
            raise RuntimeError("Dimensione dell'indice incompatibile con il modello.")
        scores = (matrix @ vector).astype(np.float64)
        scores[~present] = -np.inf
        if exclude_id is not None:
            for i, r in enumerate(rows):
                if r["id"] == exclude_id:
                    scores[i] = -np.inf
        order = np.argsort(-scores, kind="stable")
        order = order[np.isfinite(scores[order])]
        if threshold is not None and len(order):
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
