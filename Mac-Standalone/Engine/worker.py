"""Private, newline-framed JSON IPC to the native window. No listening sockets."""
import asyncio
import base64
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from native_store import NativeStorage, QFILES, StorageError, atomic_json, destination, install, plan

MAX_BODY = 24 * 1024**2
PIPE = os.fdopen(os.dup(1), "w", buffering=1)
os.dup2(2, 1)
write_lock = threading.Lock()
config_file = Path(sys.argv[1])
client = None
store = None


def emit(record):
    with write_lock:
        PIPE.write(json.dumps(record, ensure_ascii=True, separators=(",",":")) + "\n")


def check_models(volume):
    from photomind.engine import verify_model
    verify_model(volume)
    if volume.config["tier"] == "plus":
        for name,(size,_) in QFILES.items():
            f = volume.safe(volume.qdir/name)
            if not f.is_file() or f.stat().st_size != size:
                raise StorageError("Qwen incompleto. Ripeti la preparazione Plus.")


def activate(cfg):
    global store, client
    volume = NativeStorage(cfg,config_file)
    volume.activate()
    check_models(volume)
    import torch
    if not torch.backends.mps.is_available():
        raise StorageError("Metal non è disponibile. È richiesto un Mac Apple Silicon.")
    import httpx
    from photomind.server import create_app
    os.environ["PHOTOMIND_FFMPEG"] = str(HERE.parent/"tools/ffmpeg")
    app = create_app(volume)
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://localhost",trust_env=False)
    store = volume
    return {"ready":True,"folder":str(volume.root),"tier":cfg["tier"]}


def answer(photo, question):
    store.guard()
    if store.config["tier"] != "plus":
        raise StorageError("Scegli Plus in Impostazioni AI.")
    if not isinstance(question,str) or not 1 <= len(question.strip()) <= 500:
        raise ValueError("Scrivi una domanda tra 1 e 500 caratteri.")
    from photomind.catalog import Catalog
    thumbnail = Catalog(store).thumbnail(int(photo))
    model, projection = [str(store.safe(store.qdir/name)) for name in QFILES]
    cmd = [str(HERE.parent/"tools/llama/llama-mtmd-cli"), "--offline", "-m",model,
           "--mmproj",projection,"--image",str(thumbnail),"-c","4096","-n","220","--temp","0.1",
           "-p","Rispondi brevemente in italiano in base alla fotografia. Se un dettaglio non è visibile, dichiaralo. "+question]
    result = subprocess.run(cmd,cwd=store.path("tmp"),capture_output=True,stdin=subprocess.DEVNULL,timeout=240)
    if result.returncode:
        raise StorageError("Qwen non ha completato la risposta. " + result.stderr.decode(errors="replace")[-350:])
    text = result.stdout.decode(errors="replace").strip()
    if not text:
        raise StorageError("Qwen non ha prodotto testo.")
    return {"answer":text}


async def dispatch(msg):
    op = msg["op"]
    if op == "state":
        if not config_file.is_file():
            return {"ready":False}
        return activate(json.loads(config_file.read_text()))
    if op in {"plan","install"}:
        cfg = destination(msg["path"],msg["tier"])
        volume = NativeStorage(cfg,config_file)
        if op == "plan":
            return plan(volume)
        if client is not None:
            current = await client.get("/api/status")
            if current.status_code == 200 and current.json()["job"]["state"] == "running":
                raise StorageError("Attendi la fine dell’indicizzazione prima di cambiare configurazione.")
        install(volume,lambda text:emit({"progress":text}))
        result = activate(cfg)
        atomic_json(config_file,cfg)
        return result
    if store is None or client is None:
        raise StorageError("Completa prima l’inizializzazione.")
    if op == "answer":
        return answer(msg["photo"],msg["question"])
    if op != "resource":
        raise ValueError("Comando sconosciuto.")
    url = urlsplit(msg["path"])
    if url.scheme or url.netloc or not url.path.startswith("/api/") or url.path == "/api/shutdown":
        raise ValueError("Percorso non disponibile.")
    raw = base64.b64decode(msg.get("body",""),validate=True)
    if len(raw) > MAX_BODY:
        raise ValueError("Allegato oltre 24 MB.")
    resp = await client.request(msg.get("method","GET"),msg["path"],content=raw,headers=msg.get("headers",{}))
    return {"code":resp.status_code,"type":resp.headers.get("content-type","application/octet-stream"),
            "body":base64.b64encode(resp.content).decode()}


async def main():
    try:
        os.setpgid(0,0)
    except PermissionError:
        pass
    for line in sys.stdin.buffer:
        msg = {}
        try:
            msg = json.loads(line)
            value = await dispatch(msg)
            emit({"id":msg["id"],"result":value})
        except Exception as exc:
            emit({"id":msg.get("id"),"error":str(exc) or type(exc).__name__})

if __name__ == "__main__":
    asyncio.run(main())
