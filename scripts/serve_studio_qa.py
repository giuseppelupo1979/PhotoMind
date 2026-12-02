"""Open an isolated Studio test service against the existing index and the same verified model."""

import argparse
import sqlite3
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from photomind.storage import DEFAULT_CONFIG, Storage


class QAStorage(Storage):
    def __init__(self, config_path):
        self.scope = "benchmarks/qa-studio-" + uuid.uuid4().hex
        super().__init__(config_path)

    def path(self, relative):
        if relative == "data/studio.sqlite3" or relative.startswith("studio/"):
            return super().path(self.scope + "/" + relative)
        return super().path(relative)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--port", type=int, default=8792)
    parser.add_argument(
        "--source",
        help="limita il collaudo alle foto indicizzate da questa cartella (es. il campione Mondello)",
    )
    args = parser.parse_args()
    if args.source:
        from photomind.catalog import Catalog

        root = str(Path(args.source).expanduser().resolve())
        unfiltered = Catalog.rows
        # Read-only view: the personal catalog keeps every photo, the fixture sees only the sample.
        Catalog.rows = lambda self: [r for r in unfiltered(self) if r["root"] == root]
    store = QAStorage(args.config)
    store.activate()
    import uvicorn
    from starlette.responses import JSONResponse

    from photomind.server import create_app

    store.path("data/studio.sqlite3").parent.mkdir(parents=True, exist_ok=True)
    app = create_app(store)
    # Copy only derived image descriptors. Personal project history stays outside the fixture.
    source = store.safe(store.root / "data/studio.sqlite3")
    if source.is_file():
        with sqlite3.connect(store.path("data/studio.sqlite3")) as target:
            target.execute("ATTACH DATABASE ? AS existing", (source.as_uri() + "?mode=ro",))
            target.execute("INSERT INTO main.cache SELECT * FROM existing.cache")

    @app.get("/api/studio/test-mode")
    def isolated():
        return {"isolated": True}

    @app.middleware("http")
    async def fixed_gallery(request, call_next):
        if request.url.path in {"/api/index", "/api/shutdown"}:
            return JSONResponse({"detail": "Il servizio di collaudo usa un indice fisso."}, status_code=403)
        return await call_next(request)

    print("Dati dei progetti di prova:", store.path("studio/media").parent.parent, flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
