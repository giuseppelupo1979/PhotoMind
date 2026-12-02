import argparse
import json
import platform
import time
from pathlib import Path

from .catalog import Relevance
from .storage import DEFAULT_CONFIG, Storage, StorageError, configure, save_config


def main():
    parser = argparse.ArgumentParser(description="PhotoMind AI — ricerca fotografica locale")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    subs = parser.add_subparsers(dest="command", required=True)
    cfg = subs.add_parser("configure")
    cfg.add_argument("--volume", required=True)
    subs.add_parser("doctor")
    subs.add_parser("download")
    subs.add_parser("verify-model")
    index = subs.add_parser("index")
    index.add_argument("folder")
    index.add_argument("--limit", type=int, default=50)
    search = subs.add_parser("search")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=12)
    search.add_argument("--relevance", choices=[mode.value for mode in Relevance], default=Relevance.balanced.value)
    subs.add_parser("prune", help="dimentica le foto cancellate e libera anteprime e allegati orfani")
    serve = subs.add_parser("serve")
    serve.add_argument("--port", type=int)
    serve.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "configure":
            s = configure(args.volume, args.config)
            print(f"PhotoMind configurato su {s.root}")
            return
        s = Storage(args.config)
        s.activate(online=args.command == "download")
        if args.command == "doctor":
            import torch

            report = {
                "macos": platform.mac_ver()[0],
                "architecture": platform.machine(),
                "python": platform.python_version(),
                "torch": torch.__version__,
                "mps_built": torch.backends.mps.is_built(),
                "mps_available": torch.backends.mps.is_available(),
                "root": str(s.root),
                "uuid": s.uuid,
                "model_ready": (s.model_dir / "photomind-manifest.json").exists(),
                "offline_default": True,
                "internal_fallback": False,
            }
        elif args.command in ("download", "verify-model"):
            from .engine import download, verify_model

            report = download(s) if args.command == "download" else verify_model(s, full=True)
        elif args.command in ("index", "search"):
            from .catalog import Catalog
            from .engine import Encoder

            enc = Encoder(s)
            cat = Catalog(s)
            if args.command == "index":
                report = cat.index(args.folder, enc, args.limit)
                s.config["sample_source"] = str(Path(args.folder).expanduser().resolve())
                save_config(s.config_path, s.config)
            else:
                tick = time.perf_counter()
                report = {
                    "results": cat.search(enc.text(args.query), args.limit, relevance=Relevance(args.relevance)),
                    "seconds": time.perf_counter() - tick,
                }
        elif args.command == "prune":
            from .server import maintenance

            report = maintenance(s)
        elif args.command == "serve":
            import uvicorn

            from .server import create_app

            port = args.port or s.config.get("port", 8787)
            if args.open_browser:
                import threading
                import webbrowser

                threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
            server = uvicorn.Server(
                uvicorn.Config(
                    create_app(s, shutdown_callback=lambda: setattr(server, "should_exit", True)),
                    host="127.0.0.1",
                    port=port,
                    access_log=False,
                )
            )
            server.run()
            return
        print(json.dumps(report, indent=2, ensure_ascii=False))
    except (StorageError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"PhotoMind: {exc}\n")
