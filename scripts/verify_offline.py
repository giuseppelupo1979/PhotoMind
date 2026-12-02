"""Prove inference works when Python socket connections are blocked."""

import json
import socket
import time

from photomind.storage import Storage

s = Storage()
s.activate()
attempts = []


def deny(self, address):
    attempts.append(str(address))
    raise RuntimeError("Network disabled for offline inference verification")


socket.socket.connect = deny
socket.socket.connect_ex = deny
from photomind.catalog import Catalog
from photomind.engine import Encoder

encoder = Encoder(s)
catalog = Catalog(s)
tick = time.perf_counter()
results = catalog.search(encoder.text("una bambina al pianoforte con lucine luminose"), 3)
report = {
    "python_socket_connections_blocked": True,
    "attempted_connections": attempts,
    "model_loaded_from_p3": str(s.model_dir),
    "device": encoder.device,
    "seconds": time.perf_counter() - tick,
    "top3": [r["name"] for r in results],
}
s.path("benchmarks/offline-verification.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
assert not attempts, "A library tried to use the network"
assert results, "Empty search results"
