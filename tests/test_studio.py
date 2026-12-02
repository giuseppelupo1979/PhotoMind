import io
import subprocess
import wave
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest
from conftest import TestEncoder
from fastapi.testclient import TestClient
from PIL import Image, TiffImagePlugin

from photomind.catalog import Catalog, image_read
from photomind.server import create_app
from photomind.studio_state import Project, Region


@pytest.fixture
def studio(storage, images):
    cat = Catalog(storage)
    cat.index(images, TestEncoder())
    client = TestClient(create_app(storage, TestEncoder), base_url="http://127.0.0.1")
    client.headers["X-PhotoMind-Token"] = client.get("/api/status").json()["token"]
    return client, cat


def test_regional_modes_and_project_revision(studio, storage):
    c, cat = studio
    photos = cat.gallery()
    reds = c.post("/api/studio/details", json={"query": "rosso"}).json()
    assert [r["name"] for r in reds] == ["red.jpg"]
    for mode in ("geometry", "light", "semantic"):
        res = c.post(
            "/api/studio/details",
            json={"photo": photos[0]["id"], "region": {"x": 0.2, "y": 0.2, "w": 0.6, "h": 0.5}, "mode": mode},
        )
        assert res.status_code == 200 and len(res.json()) == 2
        for hit in res.json():
            x, y, w, h = hit["box"]
            assert 0 <= x < x + w <= 1.00001 and 0 <= y < y + h <= 1.00001
    assert c.post("/api/studio/details", json={"photo": 999}).status_code == 404
    project = {
        "name": "Parete sud",
        "a": {"order": [1, 2], "locked": [2]},
        "wall": {"frames": [{"photo": 1, "x": 5, "y": 7, "width": 62}]},
    }
    saved = c.post("/api/studio/projects", json=project).json()
    path = "/api/studio/projects/" + saved["id"]
    for rev, expected in [(1, 200), (1, 409)]:
        assert c.put(path, json={"rev": rev, "project": project}).status_code == expected
    assert c.get(path).json()["project"]["a"]["locked"] == [2]
    storage.available = False
    assert c.get(path).status_code == 503


def test_discovery_uses_dates_and_directories(studio, images):
    c, cat = studio
    for name in ["red.jpg", "blue.jpg"]:
        with Image.open(images / name) as src:
            im = src.copy()
            exif = im.getexif()
            exif[36867] = "2018:05:01 09:00:00"
            im.save(images / name, exif=exif)
    with Image.open(images / "green.jpg") as src:
        im = src.copy()
        exif = im.getexif()
        exif[36867] = "2023:05:01 09:00:00"
        im.save(images / "green.jpg", exif=exif)
    sub = images / "altro servizio"
    sub.mkdir()
    Image.new("RGB", (90, 60), "yellow").save(sub / "gialla.jpg")
    cat.index(images, TestEncoder())
    ids = {r["name"]: r["id"] for r in cat.gallery()}
    body = {"seeds": [ids["red.jpg"], ids["blue.jpg"]], "brief": "Una figura", "different": True}
    hits = c.post("/api/studio/discover", json=body).json()
    assert {r["name"] for r in hits} == {"green.jpg", "gialla.jpg"}
    assert next(r["date"] for r in hits if r["name"] == "green.jpg") == "2023-05-01"
    hits = c.post("/api/studio/discover", json={**body, "exclude": [ids["green.jpg"]]}).json()
    assert [r["name"] for r in hits] == ["gialla.jpg"]


def test_geometry_and_ambiguity(studio, images):
    c, cat = studio
    rng = np.random.default_rng(16)
    a = Image.fromarray(rng.integers(10, 245, (560, 680, 3), dtype=np.uint8))
    a.save(images / "original.png")
    cat.index(images, TestEncoder())
    buf = io.BytesIO()
    a.crop((100, 55, 595, 480)).rotate(4).resize((410, 360)).save(buf, "JPEG", quality=78)
    r = c.post("/api/studio/original", content=buf.getvalue()).json()
    assert r["status"] == "candidato" and r["results"][0]["name"] == "original.png"
    a.save(images / "second.png")
    cat.index(images, TestEncoder())
    r = c.post("/api/studio/original", content=buf.getvalue()).json()
    assert r["status"] == "ambiguo" and len(r["results"][0]["evidence"]) >= 2
    ids = [p["id"] for p in r["results"]]
    assert c.get("/api/studio/places/" + str(ids[0])).json()[0]["id"] == ids[1]
    result = c.post("/api/studio/align", json={"first": ids[0], "second": ids[1]})
    assert result.status_code == 200 and Image.open(io.BytesIO(result.content)).size == a.size
    blank = io.BytesIO()
    Image.new("L", (100, 150), 255).save(blank, "PNG")
    assert c.post("/api/studio/original", content=blank.getvalue()).json()["status"] == "nessuno"


def test_print_timeline_and_exports(studio, storage, tmp_path):
    c, cat = studio
    wav = io.BytesIO()
    with wave.open(wav, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(48000)
        sound.writeframes(bytes(9600))
    audio = None
    if any(Path(p).is_file() for p in ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg"]):
        voice = c.post("/api/studio/media/voice", content=wav.getvalue())
        assert voice.status_code == 200
        audio = voice.json()["id"]
        assert c.get("/api/studio/media/" + audio + "/voice").status_code == 200
    project = Project(
        name="A & B",
        a={"order": [3, 1], "locked": [1]},
        decisions=[
            {
                "before": 1,
                "after": 3,
                "note": "Taglio & luce",
                "created": "2026-12-02",
                "region": Region(x=0.2, y=0.1, w=0.4, h=0.6),
                "audio": audio,
            }
        ],
    )
    ident = c.post("/api/studio/projects", json=project.model_dump()).json()["id"]
    base = "/api/studio/projects/" + ident + "/export/"
    xml = c.post(base + "fcpxml")
    assert xml.status_code == 200
    root = ET.fromstring(xml.content)
    assert len(root.findall(".//asset-clip")) == 3 + bool(audio)
    assert root.find(".//marker").get("note") == "Taglio & luce"
    file = tmp_path / "Decisioni.fcpxml"
    file.write_bytes(xml.content)
    dtd = Path(
        "/Applications/Final Cut Pro.app/Contents/Frameworks/Interchange.framework/Versions/A/Resources/FCPXMLv1_10.dtd"
    )
    if dtd.is_file():
        subprocess.run(["/usr/bin/xmllint", "--noout", "--dtdvalid", dtd.as_uri(), str(file)], check=True)
    tsv = c.get(base + "tsv").text.splitlines()
    assert len(tsv) == 3 and tsv[1].startswith("1\t") and tsv[2].startswith("2\t")
    assert c.get(base + "pdf").content.startswith(b"%PDF")
    proof = c.get("/api/studio/proof/1?width=90&x=0&y=1").content
    assert proof.startswith(b"%PDF") and b"/MediaBox" in proof
    assert c.get("/api/studio/proof/1?width=0").status_code == 422


def test_decode_synthetic_dng(tmp_path):
    raw = (np.random.default_rng(42).random((256, 256)) * 3800 + 50).astype("uint16")
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    tags[262] = 32803
    matrix = tuple(TiffImagePlugin.IFDRational(v) for v in [1, 0, 0, 0, 1, 0, 0, 0, 1])
    for key, kind, val in [
        (50706, 1, bytes([1, 4, 0, 0])),
        (50707, 1, bytes([1, 1, 0, 0])),
        (50708, 2, "PhotoMind Test"),
        (33421, 3, (2, 2)),
        (33422, 1, bytes([0, 1, 1, 2])),
        (50714, 3, 0),
        (50717, 4, 4095),
        (50778, 3, 21),
        (50721, 10, matrix),
    ]:
        tags.tagtype[key] = kind
        tags[key] = val
    path = tmp_path / "chart.dng"
    Image.fromarray(raw).save(path, format="TIFF", tiffinfo=tags)
    before = path.read_bytes()
    im, digest, _ = image_read(path)
    assert im.mode == "RGB" and im.size == (256, 256) and len(digest) == 64 and path.read_bytes() == before
