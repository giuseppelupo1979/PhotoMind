"""Persistent editorial projects and their physical layout, separate from the photo index."""

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

PhotoID = Annotated[int, Field(gt=0)]
Fraction = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
AssetID = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Region(Record):
    x: Fraction = 0
    y: Fraction = 0
    w: Fraction = 1
    h: Fraction = 1

    @model_validator(mode="after")
    def check_extent(self):
        if min(self.w, self.h) < 0.008 or self.x + self.w > 1.00001 or self.y + self.h > 1.00001:
            raise ValueError("Il ritaglio deve essere interamente dentro la fotografia.")
        return self

    def pixels(self, size):
        w, h = size
        return (
            int(self.x * w),
            int(self.y * h),
            min(w, round((self.x + self.w) * w)),
            min(h, round((self.y + self.h) * h)),
        )


class Decision(Record):
    before: PhotoID
    after: PhotoID
    region: Region = Field(default_factory=Region)
    note: str = Field(max_length=4000)
    audio: AssetID | None = None
    created: str = Field(max_length=48)


class Frame(Record):
    photo: PhotoID
    x: float = Field(ge=0, le=5000)
    y: float = Field(ge=0, le=2000)
    width: float = Field(ge=2, le=500)
    border: float = Field(default=2, ge=0, le=50)


class Wall(Record):
    width: float = Field(default=400, ge=20, le=5000)
    height: float = Field(default=250, ge=20, le=2000)
    background: AssetID | None = None
    frames: list[Frame] = Field(default_factory=list, max_length=100)


class Edition(Record):
    order: list[PhotoID] = Field(default_factory=list, max_length=250)
    locked: list[PhotoID] = Field(default_factory=list, max_length=250)

    @model_validator(mode="after")
    def unique_order(self):
        if len(set(self.order)) != len(self.order) or not set(self.locked).issubset(self.order):
            raise ValueError("Sequenza o blocchi incoerenti.")
        return self


class Project(Record):
    name: str = Field(min_length=1, max_length=140)
    brief: str = Field(default="", max_length=1500)
    a: Edition = Field(default_factory=Edition)
    b: Edition = Field(default_factory=Edition)
    edition: Literal["a", "b"] = "a"
    decisions: list[Decision] = Field(default_factory=list, max_length=500)
    discoveryBrief: str = Field(default="", max_length=1000)
    references: list[PhotoID] = Field(default_factory=list, max_length=2)
    dismissed: list[PhotoID] = Field(default_factory=list, max_length=2000)
    saved: list[PhotoID] = Field(default_factory=list, max_length=2000)
    wall: Wall = Field(default_factory=Wall)


class StudioDB:
    def __init__(self, storage):
        self.storage = storage
        with self.open() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, rev INTEGER, modified TEXT, payload TEXT);
                CREATE TABLE IF NOT EXISTS search_reviews(
                    query TEXT, kind TEXT, photo INTEGER, signature TEXT, decision TEXT NOT NULL,
                    PRIMARY KEY(query,kind,photo,signature));
                CREATE TABLE IF NOT EXISTS cache(photo INTEGER, kind TEXT, signature TEXT, data BLOB,
                    PRIMARY KEY(photo,kind));
            """)

    @contextmanager
    def open(self):
        self.storage.guard()
        db = sqlite3.connect(self.storage.path("data/studio.sqlite3"), timeout=25)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def reviews(self, query, kind):
        with self.open() as db:
            return db.execute(
                "SELECT photo, signature, decision FROM search_reviews WHERE query=? AND kind=? ORDER BY photo",
                (query, kind),
            ).fetchall()

    def review(self, query, kind, photo, signature, decision):
        key = (query, kind, photo, signature)
        with self.open() as db:
            if decision == "clear":
                db.execute("DELETE FROM search_reviews WHERE query=? AND kind=? AND photo=? AND signature=?", key)
            else:
                db.execute("INSERT OR REPLACE INTO search_reviews VALUES(?,?,?,?,?)", (*key, decision))

    def projects(self):
        with self.open() as db:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT id,rev,modified,json_extract(payload,'$.name') AS name FROM projects ORDER BY modified DESC"
                )
            ]

    def project(self, ident):
        with self.open() as db:
            row = db.execute("SELECT rev,payload FROM projects WHERE id=?", (ident,)).fetchone()
        if row is None:
            raise KeyError(ident)
        return {"id": ident, "rev": row["rev"], "project": json.loads(row["payload"])}

    def save(self, project, ident=None, rev=0):
        now = datetime.now(timezone.utc).isoformat()
        with self.open() as db:
            if ident is None:
                ident = uuid.uuid4().hex
                db.execute("INSERT INTO projects VALUES(?,1,?,?)", (ident, now, project.model_dump_json()))
            elif (
                db.execute(
                    "UPDATE projects SET rev=rev+1,modified=?,payload=? WHERE id=? AND rev=?",
                    (now, project.model_dump_json(), ident, rev),
                ).rowcount
                != 1
            ):
                raise ValueError("Il progetto è cambiato in un’altra scheda. Riaprilo prima di salvare.")
        return {"id": ident, "rev": rev + 1, "project": project.model_dump()}

    def forget_cache(self, known_photos):
        """Drop cached measurements of photos no longer in the catalog. Returns the row count."""
        with self.open() as db:
            db.execute("CREATE TEMP TABLE keep(id INTEGER PRIMARY KEY)")
            db.executemany("INSERT INTO keep VALUES(?)", ((int(i),) for i in known_photos))
            return db.execute("DELETE FROM cache WHERE photo NOT IN (SELECT id FROM keep)").rowcount

    @contextmanager
    def read_cache(self):
        # Reuse a read connection for a scan. Validate the volume again before each write.
        with self.open() as db:

            def read(row, kind, compute):
                hit = db.execute(
                    "SELECT data FROM cache WHERE photo=? AND kind=? AND signature=?", (row["id"], kind, row["sha256"])
                ).fetchone()
                return hit[0] if hit is not None else self.cached(row, kind, compute)

            yield read
            self.storage.guard()

    def cached(self, row, kind, compute):
        signature = row["sha256"]
        with self.open() as db:
            hit = db.execute(
                "SELECT data FROM cache WHERE photo=? AND kind=? AND signature=?", (row["id"], kind, signature)
            ).fetchone()
        if hit:
            return hit[0]
        data = compute()
        with self.open() as db:
            db.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?,?)", (row["id"], kind, signature, data))
        return data
