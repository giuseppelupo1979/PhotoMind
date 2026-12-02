import csv
import io
import os
import re
import shutil
import subprocess
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response
from PIL import Image, ImageOps
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from . import chroma
from . import studio_exports as exports
from . import studio_vision as vision
from .catalog import TEXT_THRESHOLDS, Relevance
from .imaging import IMAGE_ERRORS, open_image
from .search_intent import SearchMode, interpret, query_key
from .studio_state import AssetID, Fraction, PhotoID, Project, Record, Region, StudioDB


class Update(Record):
    rev: int = Field(ge=1)
    project: Project


class Detail(Record):
    query: str = Field(default="", max_length=500)
    photo: PhotoID | None = None
    region: Region = Field(default_factory=Region)
    mode: Literal["semantic", "geometry", "light"] = "semantic"
    relevance: Relevance = Relevance.balanced


class SearchReview(Record):
    query: str = Field(min_length=1, max_length=500)
    mode: SearchMode = "auto"
    photo: PhotoID
    signature: str = Field(pattern=r"^[a-f0-9]{64}$")
    decision: Literal["keep", "hide", "clear"]


class ColourQuery(Record):
    query: str = Field(default="", max_length=160)
    photo: PhotoID | None = None
    region: Region = Field(default_factory=Region)
    minimum: Fraction = 0.10
    require_all: bool = False


class Discover(Record):
    seeds: list[PhotoID] = Field(min_length=1, max_length=8)
    brief: str = Field(default="", max_length=1000)
    different: bool = True
    exclude: list[PhotoID] = Field(default_factory=list, max_length=2500)


class Compare(Record):
    first: PhotoID
    second: PhotoID


def as_image(data):
    try:
        with open_image(data) as original:
            if original.width * original.height > 65_000_000:
                raise ValueError("Immagine troppo grande.")
            return ImageOps.exif_transpose(original).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Carica una fotografia JPEG, PNG o WebP leggibile, fino a 65 megapixel.") from exc


async def body_bytes(req, maximum):
    data = bytearray()
    async for chunk in req.stream():
        if len(data) + len(chunk) > maximum:
            raise HTTPException(413, "File troppo grande.")
        data.extend(chunk)
    if not data:
        raise HTTPException(422, "File vuoto.")
    return bytes(data)


def attachment(data, name, kind):
    return Response(data, media_type=kind, headers={"Content-Disposition": f'attachment; filename="{name}"'})


def routes(storage, catalog, encoder, operation):
    router = APIRouter(prefix="/api/studio")
    db = StudioDB(storage)
    media = storage.path("studio/media")
    media.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def exclusive():
        if not operation.acquire(blocking=False):
            raise HTTPException(409, "Altra elaborazione in corso. Riprova tra poco.")
        try:
            storage.guard()
            yield
        finally:
            operation.release()

    def rows():
        return catalog.available()

    def thumb(r):
        # Thumbnail-derived caches follow the thumbnail, which changes when a photo is re-encoded.
        return {**r, "sha256": r["sha256"] + ":" + r["indexed_at"]}

    def row(ident):
        with catalog.connect() as conn:
            r = conn.execute("SELECT * FROM photos WHERE id=?", (ident,)).fetchone()
        if r is None or not Path(r["path"]).is_file():
            raise HTTPException(404, "Originale non disponibile.")
        return dict(r)

    def preview(ident):
        with Image.open(catalog.thumbnail(ident)) as im:
            return im.convert("RGB")

    def get_project(ident):
        try:
            return db.project(ident)
        except KeyError:
            raise HTTPException(404, "Progetto non trovato.") from None

    def shoot(r, cache=db.cached):
        def read_date():
            try:
                with open_image(r["path"]) as source:
                    exif = source.getexif()
                    value = exif.get_ifd(0x8769).get(36867) or exif.get(36867)
                    if value and re.match(r"^\d{4}:\d{2}:\d{2}", str(value)):
                        return str(value)[:10].replace(":", "-").encode("ascii")
            except (*IMAGE_ERRORS, TypeError, KeyError):
                pass
            return b""

        date = cache(r, "date-original-v1", read_date).decode("ascii")
        return str(Path(r["path"]).parent), date

    def geometry(r, cache=db.cached):
        return vision.unpack(cache(thumb(r), "sift1050-v1", lambda: vision.features(preview(r["id"]))))

    def matches(query, omit=None):
        hits = []
        with db.read_cache() as cache:
            for ident, r in rows().items():
                if ident == omit:
                    continue
                match = vision.register(query, geometry(r, cache))
                if match:
                    hits.append({**catalog.public(r), "date": shoot(r, cache)[1], **match})
        hits.sort(key=lambda hit: -hit["strength"])
        return hits[:12]

    @router.get("/projects")
    def list_projects():
        return db.projects()

    @router.post("/projects")
    def new_project(project: Project):
        return db.save(project)

    @router.get("/projects/{ident}")
    def load_project(ident: AssetID):
        return get_project(ident)

    @router.put("/projects/{ident}")
    def save_project(ident: AssetID, body: Update):
        try:
            return db.save(body.project, ident, body.rev)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @router.post("/details")
    def details(body: Detail):
        with exclusive():
            return detail_hits(body)[:16]

    def detail_hits(body):
        with db.read_cache() as cache:
            if body.photo:
                row(body.photo)
                im = preview(body.photo)
                crop = im.crop(body.region.pixels(im.size))
                if body.mode == "semantic":
                    vec = encoder().images([crop])[0]
                else:
                    vec = vision.appearance(crop)[0 if body.mode == "geometry" else 1]
            elif body.query.strip() and body.mode == "semantic":
                vec = encoder().text(body.query)
            else:
                raise HTTPException(422, "Scrivi una descrizione o seleziona un dettaglio.")
            found = []
            for ident, r in rows().items():
                if ident == body.photo:
                    continue
                entry = regions(r, cache)
                scores = entry[body.mode] @ vec
                index = int(np.argmax(scores))
                found.append({**catalog.public(r, scores[index]), "box": entry["boxes"][index].tolist()})
            found.sort(key=lambda x: -x["score"])
            if not body.photo and found:
                floor, relative = TEXT_THRESHOLDS[body.relevance]
                cutoff = max(floor, relative * found[0]["score"])
                found = [x for x in found if x["score"] >= cutoff]
            return found

    def regions(r, cache=db.cached):
        return vision.unpack(
            cache(thumb(r), "regions-v1:" + storage.model_key, lambda: vision.region_data(preview(r["id"]), encoder()))
        )

    def colour_data(r, cache=db.cached):
        return vision.unpack(cache(r, "srgb-icc-hist16-v1", lambda: chroma.descriptor(colour_preview(r))))

    def warm(progress=None):
        """Precompute every Studio cache so the first detail, colour or place search is immediate."""
        data = rows()
        failures = 0
        with db.read_cache() as cache:
            for n, r in enumerate(data.values()):
                storage.guard(min_free=64 * 1024**2)
                try:
                    shoot(r, cache)
                    geometry(r, cache)
                    colour_data(r, cache)
                    regions(r, cache)
                except (*IMAGE_ERRORS, KeyError):
                    failures += 1
                if progress:
                    progress({"phase": "studio", "done": n + 1, "total": len(data), "current": Path(r["path"]).name})
        return {"photos": len(data), "failures": failures}

    def colour_preview(r):
        return chroma.colour_preview(Path(r["path"]), lambda: preview(r["id"]))

    def colour_target(body):
        if body.photo is not None:
            im = colour_preview(row(body.photo))
            return chroma.target_from_photo(im.crop(body.region.pixels(im.size)))
        return text_palette(body.query)

    def text_palette(query):
        try:
            return chroma.target_from_text(query)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    def colour_hits(target, minimum, require_all=False, omit=None, candidates=None, palettes=False):
        hits = []
        with db.read_cache() as cache:
            for ident, r in rows().items():
                if ident == omit or (candidates is not None and ident not in candidates):
                    continue
                data = colour_data(r, cache)
                match = chroma.measure(data, target, minimum, require_all)
                if match is not None:
                    hit = {**catalog.public(r), **match}
                    if palettes:
                        hit["palette"] = chroma.dominant(data)
                    hits.append(hit)
        return sorted(hits, key=lambda h: (-h["score"], h["id"]))

    @router.post("/colors")
    def colors(body: ColourQuery):
        with exclusive():
            target = colour_target(body)
            hits = colour_hits(target, body.minimum, body.require_all, body.photo, palettes=True)
            return {
                "target": chroma.target_swatches(target),
                "temperature": isinstance(target, str),
                "results": hits[:50],
                "total": len(hits),
            }

    @router.get("/search")
    def gallery_search(q: str, mode: SearchMode = "auto", relevance: Relevance = Relevance.balanced, limit: int = 24):
        if not q.strip() or len(q) > 500 or not 1 <= limit <= 100:
            raise HTTPException(400, "Scrivi da 1 a 500 caratteri e scegli da 1 a 100 risultati.")
        start = time.perf_counter()
        intent = interpret(q, mode)
        target = None
        minimum = None
        if intent.kind in {"color", "mixed"}:
            target = text_palette(intent.palette or intent.text)
            levels = (0.10, 0.30, 0.50) if isinstance(target, str) else (0.02, 0.10, 0.30)
            minimum = dict(zip((Relevance.broad, Relevance.balanced, Relevance.strict), levels, strict=True))[relevance]
        with exclusive():
            if intent.kind == "detail":
                hits = detail_hits(Detail(query=intent.text, relevance=relevance))
            elif intent.kind == "color":
                hits = colour_hits(target, minimum)
            else:
                hits = catalog.search(encoder().text(intent.text), None, relevance=relevance)
                if intent.kind == "mixed":
                    candidates = {h["id"] for h in hits}
                    colours = colour_hits(target, minimum, candidates=candidates)
                    coverage = {h["id"]: h["coverage"] for h in colours}
                    hits = [dict(h, coverage=coverage[h["id"]]) for h in hits if h["id"] in coverage]
                    # Combine ranks only after both independent acceptance thresholds pass.
                    scene_rank = {h["id"]: i for i, h in enumerate(hits)}
                    color_rank = {h["id"]: i for i, h in enumerate(colours)}
                    hits.sort(key=lambda h: scene_rank[h["id"]] + color_rank[h["id"]])

            reviews = db.reviews(query_key(q), intent.kind)
            decisions = []
            if reviews:
                photos = rows()
                by_id = {hit["id"]: hit for hit in hits}
                keep, reviewed_ids = [], set()
                for review in reviews:
                    photo = photos.get(review["photo"])
                    if not photo or photo["sha256"] != review["signature"]:
                        continue
                    ident = photo["id"]
                    reviewed_ids.add(ident)
                    decisions.append({**catalog.public(photo), "decision": review["decision"]})
                    if review["decision"] == "keep":
                        keep.append({**by_id.get(ident, catalog.public(photo)), "confirmed": True})
                hits = keep + [hit for hit in hits if hit["id"] not in reviewed_ids]
            return {
                "results": hits[:limit],
                "total": len(hits),
                "reviews": decisions,
                "kind": intent.kind,
                "minimum": minimum,
                "seconds": time.perf_counter() - start,
            }

    @router.post("/search/review")
    def review_search(body: SearchReview):
        if not body.query.strip():
            raise HTTPException(422, "Scrivi prima una ricerca.")
        with exclusive():
            photo = row(body.photo)
            if photo["sha256"] != body.signature:
                raise HTTPException(409, "La foto è cambiata. Ripeti la ricerca.")
            db.review(
                query_key(body.query), interpret(body.query, body.mode).kind, body.photo, body.signature, body.decision
            )
        return {"saved": True}

    @router.post("/colors/{ident}/map")
    def color_map(ident: PhotoID, body: ColourQuery):
        with exclusive():
            r = row(ident)
            return Response(vision.jpeg(chroma.mask(colour_preview(r), colour_target(body))), media_type="image/jpeg")

    @router.post("/discover")
    def discover(body: Discover):
        with exclusive(), db.read_cache() as cache:
            data = rows()
            if any(i not in data for i in body.seeds):
                raise HTTPException(404, "Una foto di riferimento è assente.")

            def vector(r):
                return np.frombuffer(r["embedding"], dtype="<f4")

            anchor = vision.normalized(np.mean([vector(data[i]) for i in body.seeds], axis=0))
            text = encoder().text(body.brief) if body.brief.strip() else None
            sessions = {i: shoot(r, cache) for i, r in data.items()}
            anchors = [sessions[i] for i in body.seeds]
            hashes = {data[i]["sha256"] for i in body.seeds}
            skip = set(body.exclude) | set(body.seeds)
            pool = []
            for ident, r in data.items():
                if (
                    ident in skip
                    or r["sha256"] in hashes
                    or (
                        body.different
                        and any(
                            sessions[ident][0] == folder
                            and (not date or not sessions[ident][1] or sessions[ident][1] == date)
                            for folder, date in anchors
                        )
                    )
                ):
                    continue
                visual = float(vector(r) @ anchor)
                # Text and image cosines have different scales. Fuse by rank below.
                pool.append([r, visual, float(vector(r) @ text) if text is not None else 0.0, 0.0])
            for col in [1, 2] if text is not None else [1]:
                for rank, item in enumerate(sorted(pool, key=lambda p: -p[col])):
                    item[3] += 1 / (12 + rank)
            selected = []
            for item in sorted(pool, key=lambda p: -p[3]):
                r = item[0]
                if all(float(vector(r) @ vector(data[i])) < 0.965 for i in body.seeds) and all(
                    float(vector(r) @ vector(prev[0])) < 0.965 for prev in selected
                ):
                    selected.append(item)
                if len(selected) == 12:
                    break
            return [
                {
                    **catalog.public(r),
                    "collection": Path(sessions[r["id"]][0]).name,
                    "date": sessions[r["id"]][1],
                    "reference_score": round(vis, 4),
                    "text_score": round(sem, 4) if text is not None else None,
                }
                for r, vis, sem, _ in selected
            ]

    @router.post("/original")
    async def original(req: Request):
        data = await body_bytes(req, 24 * 1024**2)

        def run():
            with exclusive():
                hits = matches(vision.unpack(vision.features(as_image(data))))
                status = (
                    "nessuno"
                    if not hits
                    else "ambiguo"
                    if len(hits) > 1 and hits[1]["strength"] >= hits[0]["strength"] * 0.70
                    else "candidato"
                )
                return {"status": status, "results": hits}

        return await run_in_threadpool(run)

    @router.get("/capture/{ident}")
    def capture(ident: PhotoID):
        folder, date = shoot(row(ident))
        return {"collection": Path(folder).name, "date": date}

    @router.post("/reveal/{ident}")
    def reveal(ident: PhotoID):
        path = row(ident)["path"]
        result = subprocess.run(["/usr/bin/open", "-R", path], capture_output=True, timeout=10)
        if result.returncode:
            raise HTTPException(422, "Finder non disponibile.")
        return {"revealed": True}

    @router.get("/places/{ident}")
    def places(ident: PhotoID):
        with exclusive():
            return matches(geometry(row(ident)), ident)

    @router.post("/align")
    def align(body: Compare):
        with exclusive():
            a, b = preview(body.first), preview(body.second)
            m = vision.register(geometry(row(body.first)), geometry(row(body.second)))
            if m is None:
                raise HTTPException(422, "Riferimenti insufficienti. Usa il confronto affiancato.")
            T = np.diag([b.width, b.height, 1.0]) @ np.asarray(m["matrix"]) @ np.diag([1 / a.width, 1 / a.height, 1.0])
            aligned = cv2.warpPerspective(np.asarray(b), T, a.size, flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
            return Response(vision.jpeg(Image.fromarray(aligned)), media_type="image/jpeg")

    @router.post("/media/{kind}")
    async def new_media(kind: Literal["wall", "voice"], req: Request):
        raw = await body_bytes(req, 24 * 1024**2)
        # Decoding and FFmpeg are blocking: keep them off the event loop.
        return await run_in_threadpool(store_media, kind, raw)

    def store_media(kind, raw):
        storage.guard()
        ident = uuid.uuid4().hex
        if kind == "wall":
            im = as_image(raw)
            im.thumbnail((1800, 1800))
            storage.path("studio/media/" + ident + ".jpg").write_bytes(vision.jpeg(im))
        else:
            ff = os.environ.get("PHOTOMIND_FFMPEG") or shutil.which(
                "ffmpeg", path="/opt/homebrew/bin:/usr/local/bin:/usr/bin"
            )
            if not ff:
                raise HTTPException(422, "Installa FFmpeg per le note vocali.")
            target = storage.path("studio/media/" + ident + ".wav")
            proc = subprocess.run(
                [
                    ff,
                    "-v",
                    "error",
                    "-protocol_whitelist",
                    "pipe",
                    "-i",
                    "pipe:0",
                    "-vn",
                    "-t",
                    "120",
                    "-ac",
                    "1",
                    "-ar",
                    "48000",
                    "-c:a",
                    "pcm_s16le",
                    str(target),
                ],
                input=raw,
                capture_output=True,
                timeout=40,
            )
            if proc.returncode:
                target.unlink(missing_ok=True)
                raise HTTPException(422, "Registrazione audio illeggibile.")
        return {"id": ident}

    @router.get("/media/{ident}/{kind}")
    def get_media(ident: AssetID, kind: Literal["wall", "voice"]):
        storage.guard()
        path = storage.path("studio/media/" + ident + (".jpg" if kind == "wall" else ".wav"))
        if not path.is_file():
            raise HTTPException(404, "Allegato assente.")
        return FileResponse(path, media_type="image/jpeg" if kind == "wall" else "audio/wav")

    @router.get("/proof/{ident}")
    def print_proof(ident: PhotoID, width: float, x: Fraction = 0.5, y: Fraction = 0.5):
        if not 2 <= width <= 500:
            raise HTTPException(422, "Larghezza da 2 a 500 cm.")
        return attachment(exports.proof(row(ident)["path"], width, x, y), "Prova-A4.pdf", "application/pdf")

    @router.post("/projects/{ident}/export/fcpxml")
    def export_timeline(ident: AssetID):
        with exclusive():
            project = Project.model_validate(get_project(ident)["project"])
            try:
                return attachment(exports.timeline(project, rows(), storage), "Decisioni.fcpxml", "application/xml")
            except (ValueError, KeyError, OSError) as exc:
                raise HTTPException(422, f"Esportazione non disponibile. {exc}") from None

    @router.get("/projects/{ident}/export/{kind}")
    def export(ident: AssetID, kind: Literal["pdf", "tsv"]):
        project = Project.model_validate(get_project(ident)["project"])
        data = rows()
        try:
            if kind == "pdf":
                return attachment(exports.contact_sheet(project, data, preview), "Provino.pdf", "application/pdf")
            out = io.StringIO()
            writer = csv.writer(out, delimiter="\t")
            writer.writerow(["ordine", "originale"])
            for i, photo in enumerate(getattr(project, project.edition).order, 1):
                writer.writerow([i, data[photo]["path"]])
            return attachment(out.getvalue(), "Sequenza.tsv", "text/tab-separated-values")
        except (ValueError, KeyError, OSError) as exc:
            raise HTTPException(422, f"Esportazione non disponibile. {exc}") from None

    def referenced():
        """Photo ids and attachments that saved projects still point to."""
        photos, assets = set(), set()
        for listed in db.projects():
            project = Project.model_validate(db.project(listed["id"])["project"])
            for edition in (project.a, project.b):
                photos.update(edition.order)
            photos.update(project.references)
            photos.update(project.saved)
            photos.update(f.photo for f in project.wall.frames)
            for decision in project.decisions:
                photos.update((decision.before, decision.after))
                if decision.audio:
                    assets.add(decision.audio)
            if project.wall.background:
                assets.add(project.wall.background)
        return photos, assets

    def cleanup(min_age=86400):
        """Delete exports and unreferenced attachments older than min_age, and caches of forgotten photos."""
        _, assets = referenced()
        now = time.time()
        removed = {"media": 0, "exports": 0}
        for file in storage.path("studio/media").iterdir():
            if file.is_file() and file.stem not in assets and now - file.stat().st_mtime > min_age:
                storage.safe(file).unlink()
                removed["media"] += 1
        exports_dir = storage.path("studio/exports")
        if exports_dir.is_dir():
            for folder in exports_dir.iterdir():
                if folder.is_dir() and not folder.is_symlink() and now - folder.stat().st_mtime > min_age:
                    shutil.rmtree(storage.safe(folder))
                    removed["exports"] += 1
        with catalog.connect() as conn:
            known = [r[0] for r in conn.execute("SELECT id FROM photos")]
        removed["cache_rows"] = db.forget_cache(known)
        return removed

    router.warm = warm
    router.referenced = referenced
    router.cleanup = cleanup
    return router
