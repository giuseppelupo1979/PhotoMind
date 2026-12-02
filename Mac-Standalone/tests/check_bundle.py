"""Integration with the shipped interpreter. Use an existing prepared Mondello library on the selected disk."""

import argparse
import base64
import json
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode

parser = argparse.ArgumentParser()
parser.add_argument("app", type=Path)
parser.add_argument("volume", type=Path)
parser.add_argument("--report", type=Path)
args = parser.parse_args()
r = args.app.resolve() / "Contents/Resources"
measures = {}


class Session:
    def __init__(self, profile):
        self.p = subprocess.Popen(
            [r / "python/bin/python3.13", "-I", "-B", "-u", r / "Engine/worker.py", profile],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            env={"HOME": str(Path.home()), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "en_US.UTF-8"},
        )

    def ask(self, op, **body):
        self.p.stdin.write(json.dumps({"id": "test", "op": op, **body}) + "\n")
        self.p.stdin.flush()
        for line in self.p.stdout:
            msg = json.loads(line)
            if "progress" in msg:
                continue
            if "error" in msg:
                raise RuntimeError(msg["error"])
            return msg["result"]
        raise RuntimeError("Il motore si è chiuso.")

    def api(self, path):
        resp = self.ask("resource", path=path)
        assert resp["code"] == 200, resp
        return json.loads(base64.b64decode(resp["body"]))

    def close(self):
        self.p.stdin.close()
        assert self.p.wait(timeout=20) == 0


with tempfile.TemporaryDirectory() as test:
    profile = Path(test) / "preferences.json"
    app = Session(profile)
    try:
        assert app.ask("state") == {"ready": False}
        local = app.ask("plan", path=str(Path.home() / "Documents"), tier="base")
        assert not profile.exists() and local["download"] > 0
        for tier in ["base", "plus"]:
            layout = app.ask("plan", path=str(args.volume), tier=tier)
            assert layout["download"] == 0 and layout["enough"], "Prepara prima i pesi sul disco scelto."
            assert app.ask("install", path=str(args.volume), tier=tier)["tier"] == tier
            assert profile.is_file()
            if tier == "base":
                try:
                    app.ask("answer", photo=1, question="Descrivi")
                except RuntimeError as err:
                    assert "Plus" in str(err)
                else:
                    raise AssertionError("Plus attivo in Base")
                for q in ["colori freddi", "occhi"]:
                    data = app.api("/api/studio/search?" + urlencode({"q": q}))
                    measures[q] = {"count": data["total"], "seconds": data["seconds"]}
                    assert data["total"] > 0
    finally:
        app.close()
    app = Session(profile)
    try:
        assert app.ask("state")["tier"] == "plus"
        pics = app.api("/api/photos")["results"]
        # The personal catalog may hold more than the 25 Mondello photos; the fixture needs these three.
        assert {"_DSF8429-Modifica.jpg", "_DSC6977-Modifica.jpg", "_R005416.JPG"} <= {p["name"] for p in pics}
        for key, name, question in [
            (
                "ritratto",
                "_DSF8429-Modifica.jpg",
                "Quanti occhi della persona ritratta sono visibili? Rispondi in una frase.",
            ),
            (
                "pianoforte",
                "_DSC6977-Modifica.jpg",
                "Quanti occhi della persona al pianoforte riesci effettivamente a distinguere nella foto?",
            ),
            (
                "paesaggio",
                "_R005416.JPG",
                "In questa foto si riescono a distinguere gli occhi di una persona? Rispondi brevemente sulla base di ciò che si vede.",
            ),
        ]:
            photo = next(p for p in pics if p["name"] == name)
            t = time.monotonic()
            result = app.ask("answer", photo=photo["id"], question=question)
            assert result["answer"].strip()
            measures[key] = {"file": name, "answer": result["answer"], "seconds": round(time.monotonic() - t, 2)}
    finally:
        app.close()
if args.report:
    args.report.write_text(json.dumps(measures, indent=2, ensure_ascii=False))
print(json.dumps(measures, indent=2, ensure_ascii=False))
