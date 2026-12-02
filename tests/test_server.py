import time

from conftest import TestEncoder
from fastapi.testclient import TestClient

from photomind.server import create_app


def test_local_api_workflow_and_origin_protection(storage, images):
    client = TestClient(create_app(storage, TestEncoder), base_url="http://127.0.0.1")
    assert client.get("/").status_code == 200
    assert client.get("/api/status", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/api/status", headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.post("/api/index", json={"folder": str(images)}).status_code == 403
    token = client.get("/api/status").json()["token"]
    headers = {"X-PhotoMind-Token": token}
    assert client.post("/api/index", json={"folder": str(images), "limit": 999}, headers=headers).status_code == 422
    assert client.post("/api/index", json={"folder": str(images)}, headers=headers).status_code == 200
    for _ in range(100):
        job = client.get("/api/status").json()["job"]
        if job["state"] != "running":
            break
        time.sleep(0.02)
    assert job["state"] == "complete"
    rows = client.get("/api/search?q=red").json()["results"]
    assert rows[0]["name"] == "red.jpg"
    assert len(rows) == 1
    assert client.get("/api/search?q=red&relevance=stretta").status_code == 200
    assert client.get("/api/search?q=red&relevance=invalid").status_code == 422
    assert client.get(rows[0]["thumbnail"]).status_code == 200
    assert client.get("/api/thumbnail/999").status_code == 404
    assert client.get("/api/search?q=").status_code == 400
    assert client.get("/assets/config.local.json").status_code == 404
    storage.available = False
    assert client.get("/api/status").status_code == 503
