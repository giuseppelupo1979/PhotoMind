import io

import numpy as np
from conftest import TestEncoder
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from photomind import chroma
from photomind.catalog import Catalog
from photomind.server import create_app


def bands(parts):
    im = Image.new("RGB", (100, 100))
    draw = ImageDraw.Draw(im)
    x = 0
    for hex_color, width in parts:
        draw.rectangle((x, 0, x + width - 1, 99), fill=hex_color)
        x += width
    return im


def test_colour_area_neutrals_and_masks():
    im = bands([("#ff8800", 3), ("#777777", 97)])
    target = chroma.target_from_text("aracio")
    data = chroma.sample(im)
    assert chroma.measure(data, target, 0.1) is None
    match = chroma.measure(data, target, 0.02)
    assert abs(match["coverage"] - 0.03) < 0.001
    assert chroma.measure(chroma.sample(Image.new("RGB", (90, 50), "#777777")), target, 0) is None
    mask = np.array(chroma.mask(im, target))
    assert tuple(mask[0, 0]) == (255, 136, 0) and max(mask[0, 50]) < 70
    assert abs(sum(s["share"] for s in chroma.dominant(data)) - 1) < 0.001


def test_sunset_requires_multiple_shades():
    dusk = chroma.target_from_text("i colori del tramonto")
    one = chroma.sample(Image.new("RGB", (100, 100), "#ff8800"))
    assert chroma.measure(one, dusk, 0.02) is None
    data = chroma.sample(bands([("#ff8800", 50), ("#e589ac", 50)]))
    assert chroma.measure(data, dusk, 0.3)["families"] == 2
    assert chroma.measure(data, dusk, 0.3, require_all=True) is None
    assert chroma.measure(data, chroma.target_from_text("#ff8800 e rosa"), 0.8, True)["coverage"] == 1


def test_color_search_caption_palette_example_and_map(storage, images):
    bands([("#ff8800", 50), ("#e589ac", 50)]).save(images / "dusk.png")
    bands([("#ff8800", 3), ("#777777", 97)]).save(images / "accent.png")
    catalog = Catalog(storage)
    catalog.index(images, TestEncoder())
    ids = {r["name"]: r["id"] for r in catalog.gallery()}
    client = TestClient(create_app(storage, TestEncoder), base_url="http://127.0.0.1")
    client.headers["X-PhotoMind-Token"] = client.get("/api/status").json()["token"]

    def search(**kwargs):
        return client.post("/api/studio/colors", json=kwargs)

    assert search(query="ultramegasconosciuto").status_code == 422
    assert search(query="tramonto").json()["results"][0]["name"] == "dusk.png"
    orange = search(query="arancio", minimum=0.02).json()
    assert orange["results"][0]["name"] == "dusk.png" and any(r["name"] == "accent.png" for r in orange["results"])
    assert not any(r["name"] == "accent.png" for r in search(query="arancio", minimum=0.1).json()["results"])
    body = {"photo": ids["dusk.png"], "region": {"x": 0.05, "y": 0.1, "w": 0.3, "h": 0.6}, "minimum": 0.02}
    matches = search(**body).json()
    assert all(r["id"] != ids["dusk.png"] for r in matches["results"]) and len(matches["target"]) == 1
    response = client.post("/api/studio/colors/" + str(ids["accent.png"]) + "/map", json=body)
    assert response.status_code == 200 and Image.open(io.BytesIO(response.content)).size == (100, 100)
    storage.available = False
    assert search(query="arancio").status_code == 503


def test_tagged_lab_file_is_measured_in_srgb(tmp_path):
    from PIL import ImageCms

    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("LAB"))
    original = Image.new("RGB", (36, 24), "#ff8800")
    encoded = ImageCms.profileToProfile(original, ImageCms.createProfile("sRGB"), profile, outputMode="LAB")
    path = tmp_path / "tagged.tif"
    encoded.save(path, icc_profile=profile.tobytes())
    converted = chroma.colour_preview(path, lambda: Image.new("RGB", original.size, "gray"))
    matched = chroma.measure(chroma.sample(converted), chroma.target_from_text("arancio"), 0.9)
    assert matched and matched["coverage"] == 1
