"""Exercise known derivatives locally and measure retrieval. Reads only the explicit sample."""

import argparse
import hashlib
import io
import json
import statistics
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sample", type=Path)
    parser.add_argument("--port", default=8787, type=int)
    args = parser.parse_args()
    base = f"http://127.0.0.1:{args.port}"

    def get(path):
        return json.load(urllib.request.urlopen(base + path, timeout=90))

    token = get("/api/status")["token"]

    def post(path, data, kind):
        r = urllib.request.Request(
            base + "/api/studio/" + path, data=data, headers={"X-PhotoMind-Token": token, "Content-Type": kind}
        )
        return json.load(urllib.request.urlopen(r, timeout=600))

    sample = [r for r in get("/api/photos")["results"] if Path(r["path"]).parent.resolve() == args.sample.resolve()]
    if not sample:
        raise SystemExit("Nessuna fotografia indicizzata nella cartella richiesta.")

    def manifest():
        result = {}
        for r in sample:
            p = Path(r["path"])
            result[str(p)] = {
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                "bytes": p.stat().st_size,
                "mtime_ns": p.stat().st_mtime_ns,
            }
        return result

    before = manifest()
    start = time.monotonic()
    hits = post("details", b'{"query":"occhi"}', "application/json")
    detail_s = time.monotonic() - start

    def encoded(im):
        f = io.BytesIO()
        im.save(f, "JPEG", quality=65)
        return f.getvalue()

    cases = []
    for i, r in enumerate(sample[:20]):
        with Image.open(r["path"]) as raw:
            im = ImageOps.exif_transpose(raw).convert("RGB")
            w, h = im.size
            im = im.crop((int(w * 0.15), int(h * 0.12), int(w * 0.83), int(h * 0.89)))
            im.thumbnail((680, 680))
            if i % 2:
                im = ImageOps.grayscale(im)
            if i % 3 == 0:
                im = im.rotate(6, Image.Resampling.BICUBIC)
        t = time.monotonic()
        result = post("original", encoded(im), "image/jpeg")
        top = result["results"][0]["id"] if result["results"] else None
        cases.append(
            {"id": r["id"], "first": top, "status": result["status"], "seconds": round(time.monotonic() - t, 3)}
        )
    negatives = []
    for img in (Image.new("RGB", (300, 250), "white"), Image.effect_noise((320, 280), 70)):
        negatives.append(post("original", encoded(img), "image/jpeg")["status"])
    after = manifest()
    print(
        json.dumps(
            {
                "count": len(sample),
                "detail_seconds": round(detail_s, 3),
                "details": [{"name": r["name"], "score": r["score"], "box": r["box"]} for r in hits],
                "original_cases": cases,
                "negative_status": negatives,
                "median_original_seconds": round(statistics.median(r["seconds"] for r in cases), 3),
                "originals_intact": before == after,
                "stored_hashes_match": all(before[r["path"]]["sha256"] == r["sha256"] for r in sample),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
