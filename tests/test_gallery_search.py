import io

import numpy as np
import pytest
from conftest import TestEncoder
from fastapi.testclient import TestClient
from PIL import Image

from photomind import chroma
from photomind.catalog import Catalog
from photomind.search_intent import interpret
from photomind.server import create_app


@pytest.mark.parametrize(
    ("words", "kind"),
    [
        ("colori freddi", "color"),
        ("TONALITÀ FREDDE", "color"),
        ("foto dai toni freddi", "color"),
        ("palette calda", "color"),
        ("aracio", "color"),
        ("#ff8800", "color"),
        ("colori del tramonto", "color"),
        ("il mare", "scene"),
        ("tramonto", "scene"),
        ("in bianco e nero", "scene"),
        ("barca blu", "scene"),
        ("una persona sulla spiaggia", "scene"),
        ("occhi di un gatto", "detail"),
        ("dettaglio delle ruote", "detail"),
        ("spiaggia dai toni freddi", "mixed"),
        ("persona con colori vivaci", "scene"),
    ],
)
def test_query_interpretation(words, kind):
    assert interpret(words).kind == kind
    assert interpret(words, "scene").kind == "scene"


def test_temperature_area_and_mask():
    pixels = np.array([[[0, 0, 255], [95, 183, 199], [125, 125, 125], [215, 83, 18]]], np.uint8)
    im = Image.fromarray(pixels)
    for term, share in [("toni freddi", 0.5), ("colori caldi", 0.25)]:
        target = chroma.target_from_text(term)
        assert chroma.measure(chroma.sample(im), target, share)["coverage"] == share
        assert chroma.measure(chroma.sample(im), target, share + 0.01) is None
        assert len(chroma.target_swatches(target)) > 1
        mask = np.array(chroma.mask(im, target))
        np.testing.assert_array_equal(
            (mask == pixels).all(axis=2),
            [[True, True, False, False]] if share == 0.5 else [[False, False, False, True]],
        )


def test_using_reviews_and_retrieving_missed_photos(storage, images):
    catalog = Catalog(storage)
    catalog.index(images, TestEncoder())
    client = TestClient(create_app(storage, TestEncoder), base_url="http://localhost")
    all_photos = {r["name"]: r for r in catalog.gallery()}
    blue, red = all_photos["blue.jpg"], all_photos["red.jpg"]

    def search(q="colori freddi", **kwargs):
        resp = client.get("/api/studio/search", params={"q": q, **kwargs})
        assert resp.status_code == 200
        return resp.json()

    def vote(photo, decision, **kwargs):
        return client.post(
            "/api/studio/search/review",
            json={
                "query": "colori freddi",
                "photo": photo["id"],
                "signature": photo["sha256"],
                "decision": decision,
                **kwargs,
            },
        )

    assert search()["results"][0]["id"] == blue["id"]
    assert vote(blue, "hide").status_code == 403
    client.headers["X-PhotoMind-Token"] = client.get("/api/status").json()["token"]
    assert vote(blue, "hide").is_success
    assert search("  Colori   FREDDI ")["total"] == 0
    assert search(mode="scene")["reviews"] == []
    assert vote(red, "keep").is_success
    assert vote(red, "keep").is_success
    top = search(limit=1)
    assert len(top["reviews"]) == 2 and top["results"][0]["confirmed"]
    assert top["results"][0]["id"] == red["id"] and "coverage" not in top["results"][0]
    assert vote(red, "clear").is_success
    assert vote(blue, "clear").is_success
    assert search()["results"][0]["id"] == blue["id"]
    assert vote(blue, "hide", signature="0" * 64).status_code == 409
    assert search("occhi")["results"][0]["box"]
    assert search("barca dai toni freddi")["total"] == 0
    assert search("barca dai toni caldi")["results"][0]["id"] == red["id"]
    assert search("occhi", mode="scene")["kind"] == "scene"
    assert client.get("/api/studio/search", params={"q": "   "}).status_code == 400
    assert client.get("/api/studio/search", params={"q": "oops", "mode": "color"}).status_code == 422

    assert vote(blue, "hide").is_success
    Image.new("RGB", (80, 60), (0, 100, 255)).save(images / "blue.jpg")
    catalog.index(images, TestEncoder())
    renewed = search()
    assert not renewed["reviews"] and renewed["results"][0]["id"] == blue["id"]
    mask = client.post(f"/api/studio/colors/{blue['id']}/map", json={"query": "colori freddi"})
    assert Image.open(io.BytesIO(mask.content)).size == (80, 60)
