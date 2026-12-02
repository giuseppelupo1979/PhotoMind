"""Run only on the user-selected sample. Writes evidence to P3 and docs/reports."""

import argparse
import hashlib
import json
import os
import statistics
import time
from pathlib import Path

from photomind.storage import REPO, Storage


def manifest(source):
    result = {}
    for path in sorted(source.rglob("*")):
        if path.is_file() and not path.is_symlink():
            stat = path.stat()
            result[str(path)] = {
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "bytes": stat.st_size,
                "mtime_ns": stat.st_mtime_ns,
            }
    return result


def main():
    parser = argparse.ArgumentParser(description="Valida soltanto un campione scelto esplicitamente.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()
    source = args.folder.expanduser().resolve(strict=True)
    storage = Storage()
    storage.activate()
    from photomind.catalog import Catalog
    from photomind.engine import Encoder

    before = manifest(source)
    storage.path("benchmarks/originals-before.json").write_text(json.dumps(before, indent=2))
    encoder = Encoder(storage)
    catalog = Catalog(storage)
    print("Model loaded", encoder.load_seconds, flush=True)
    first = catalog.index(source, encoder, limit=args.limit, progress=lambda p: print(json.dumps(p), flush=True))
    second = Catalog(storage).index(source, encoder, limit=args.limit)
    queries = [
        "persone che passeggiano sulla spiaggia",
        "mare e barche",
        "fotografia in bianco e nero",
        "ombre e geometrie architettoniche",
        "persone che giocano a pallone sulla spiaggia",
        "una bicicletta",
        "una casa sulla spiaggia",
        "barche a vela in mare",
    ]
    searches = []
    for query in queries:
        tick = time.perf_counter()
        vector = encoder.text(query)
        rows = catalog.search(vector, 5)
        searches.append({"query": query, "seconds": time.perf_counter() - tick, "top5": rows})
    after = manifest(source)
    storage.path("benchmarks/originals-after.json").write_text(json.dumps(after, indent=2))
    report = {
        "source": str(source),
        "first_pass": first,
        "repeat_pass": second,
        "searches": searches,
        "search_median_seconds": statistics.median(s["seconds"] for s in searches),
        "originals_identical_sha256_size_mtime": before == after,
        "original_file_count": len(before),
        "all_cache_paths_on_p3": {
            k: v
            for k, v in os.environ.items()
            if k in ["HF_HOME", "HF_HUB_CACHE", "HF_XET_CACHE", "TORCH_HOME", "XDG_CACHE_HOME", "TMPDIR"]
        },
    }
    storage.guard()
    stamp = time.strftime("%Y%m%dT%H%M%S")
    storage.path(f"benchmarks/sample-validation-{stamp}.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False)
    )
    out = REPO / "docs" / "private" / "reports"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"sample-validation-{stamp}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    storage.config["sample_source"] = str(source)
    storage.config_path.write_text(json.dumps(storage.config, indent=2) + "\n")
    print(
        json.dumps({k: v for k, v in report.items() if k not in ["searches", "all_cache_paths_on_p3"]}, indent=2),
        flush=True,
    )
    assert before == after, "Originals changed during test"
    assert first["indexed"] + first["unchanged"] == first["selected"] and not first["errors"]
    assert second["indexed"] == 0 and second["unchanged"] == first["selected"]


if __name__ == "__main__":
    main()
