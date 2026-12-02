import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from . import __version__


def maintenance(storage, catalog=None):
    """Offline clean-up shared by the CLI and the API. Originals are never touched."""
    from .catalog import Catalog
    from .studio_api import routes

    catalog = catalog or Catalog(storage)
    studio = routes(storage, catalog, lambda: None, threading.Lock())
    return run_maintenance(catalog, studio)


def run_maintenance(catalog, studio):
    photos, _ = studio.referenced()
    report = {"catalog": catalog.prune(keep=photos)}
    report["studio"] = studio.cleanup()
    return report


def create_app(storage, encoder_factory=None, shutdown_callback=None):
    storage.activate()
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.responses import FileResponse, JSONResponse
    from pydantic import BaseModel, Field
    from starlette.middleware.trustedhost import TrustedHostMiddleware

    from .catalog import Catalog, Relevance
    from .engine import Encoder
    from .storage import StorageError, save_config

    app = FastAPI(title="PhotoMind AI", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    catalog = Catalog(storage)
    token = secrets.token_urlsafe(32)
    operation = threading.Lock()
    state = {"encoder": None, "job": {"state": "idle"}}
    web = Path(__file__).parent / "web"

    encoder_lock = threading.Lock()

    def encoder():
        with encoder_lock:
            if state["encoder"] is None:
                state["encoder"] = (encoder_factory or Encoder)(storage)
            return state["encoder"]

    from .studio_api import routes

    studio = routes(storage, catalog, encoder, operation)

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Origine non autorizzata."}, status_code=403)
        if request.method not in ("GET", "HEAD") and not secrets.compare_digest(
            request.headers.get("x-photomind-token", ""), token
        ):
            return JSONResponse({"detail": "Token locale richiesto."}, status_code=403)
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self'; script-src 'self'; frame-ancestors 'none'; connect-src 'self'",
            }
        )
        return response

    @app.exception_handler(StorageError)
    async def storage_error(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=503)

    @app.get("/")
    def home():
        return FileResponse(web / "index.html")

    @app.get("/assets/{name}")
    def asset(name: str):
        if name not in {
            "app.js",
            "style.css",
            "icon.svg",
            "studio.css",
            "studio.js",
            "studio-board.js",
            "studio-lab.js",
            "studio-color.js",
            "studio-wall.js",
        }:
            raise HTTPException(404)
        return FileResponse(web / name)

    @app.get("/api/status")
    def status():
        storage.guard()
        return {
            "name": "PhotoMind AI",
            "version": __version__,
            "count": len(catalog.gallery()),
            "storage": str(storage.root),
            "model_ready": (storage.model_dir / "photomind-manifest.json").is_file(),
            "device": "Apple Silicon · MPS",
            "token": token,
            "job": state["job"],
            "sample_source": storage.config.get("sample_source", ""),
            "sample_limit": storage.config.get("sample_limit", 50),
        }

    @app.get("/api/photos")
    def photos():
        return {"results": catalog.gallery()}

    @app.get("/api/thumbnail/{ident}")
    def thumbnail(ident: int):
        try:
            return FileResponse(catalog.thumbnail(ident), media_type="image/jpeg")
        except KeyError:
            raise HTTPException(404, "Anteprima non disponibile.") from None

    @app.get("/api/search")
    def search(q: str, limit: int = 24, relevance: Relevance = Relevance.balanced):
        if not q.strip() or len(q) > 500 or not 1 <= limit <= 100:
            raise HTTPException(400, "Inserisci una descrizione tra 1 e 500 caratteri.")
        if not operation.acquire(blocking=False):
            raise HTTPException(409, "Indicizzazione in corso. Attendi il completamento.")
        try:
            tick = time.perf_counter()
            results = catalog.search(encoder().text(q), limit, relevance=relevance)
            return {"results": results, "seconds": time.perf_counter() - tick, "query": q}
        finally:
            operation.release()

    @app.get("/api/similar/{ident}")
    def similar(ident: int):
        try:
            return {"results": catalog.similar(ident)}
        except KeyError:
            raise HTTPException(404, "Foto non trovata.") from None

    @app.post("/api/shutdown")
    def shutdown():
        if not shutdown_callback:
            raise HTTPException(409, "Arresto non disponibile in questa sessione.")
        if operation.locked():
            raise HTTPException(409, "Attendi la fine dell'operazione prima di chiudere PhotoMind.")
        threading.Timer(0.3, shutdown_callback).start()
        return {"stopped": True}

    class IndexRequest(BaseModel):
        folder: str = Field(min_length=1, max_length=4096)
        limit: int = Field(default=50, ge=1, le=200)

    @app.post("/api/index")
    def index(body: IndexRequest):
        from .catalog import candidates

        try:
            candidates(body.folder, body.limit)
        except (OSError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from None
        if not operation.acquire(blocking=False):
            raise HTTPException(409, "Un'altra operazione è in corso.")
        state["job"] = {"state": "running", "done": 0, "total": 0}

        def run():
            try:
                report = catalog.index(
                    body.folder,
                    encoder(),
                    body.limit,
                    lambda progress: state.update(job={"state": "running", "phase": "index", **progress}),
                )
                storage.config["sample_source"] = report["source"]
                save_config(storage.config_path, storage.config)
                # Precompute detail, colour and place data while the lock is still held.
                report["studio"] = studio.warm(lambda progress: state.update(job={"state": "running", **progress}))
                state["job"] = {"state": "complete", "report": report}
            except Exception as exc:
                state["job"] = {"state": "error", "error": str(exc)}
            finally:
                operation.release()

        threading.Thread(target=run, daemon=True).start()
        return {"started": True}

    app.include_router(studio)

    @app.post("/api/maintenance/prune")
    def prune():
        if not operation.acquire(blocking=False):
            raise HTTPException(409, "Un'altra operazione è in corso.")
        try:
            return run_maintenance(catalog, studio)
        finally:
            operation.release()

    @app.get("/manuale-studio")
    def studio_manual():
        return FileResponse(web.parents[1] / "docs" / "STUDIO.md", media_type="text/plain; charset=utf-8")

    @app.get("/studio")
    def studio_home():
        return FileResponse(web / "studio.html")

    return app
