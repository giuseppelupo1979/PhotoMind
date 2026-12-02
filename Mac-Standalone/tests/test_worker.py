"""The desktop engine must answer quick requests while a slow one (Qwen, a download) runs."""

import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]

HARNESS = r"""
import asyncio, sys
sys.path[:0] = [sys.argv[2], sys.argv[3]]
import worker

async def fake(msg):
    if msg["op"] == "slow":
        await asyncio.sleep(1.5)
        return {"slow": True}
    if msg["op"] == "blocking":
        await asyncio.to_thread(__import__("time").sleep, 1.5)
        return {"blocking": True}
    return {"fast": msg["n"]}

worker.dispatch = fake
asyncio.run(worker.main())
"""


def run(messages):
    proc = subprocess.Popen(
        [sys.executable, "-c", HARNESS, str(HERE / "missing-profile.json"), str(HERE / "Engine"), str(HERE.parent)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    started = time.monotonic()
    for message in messages:
        proc.stdin.write(json.dumps(message) + "\n")
    proc.stdin.flush()
    replies = []
    for _ in messages:
        line = proc.stdout.readline()
        replies.append((json.loads(line), time.monotonic() - started))
    proc.stdin.close()
    proc.wait(timeout=10)
    return replies


def test_fast_requests_overtake_slow_ones():
    replies = run(
        [
            {"id": "a", "op": "slow"},
            {"id": "b", "op": "blocking"},
            {"id": "c", "op": "fast", "n": 1},
            {"id": "d", "op": "fast", "n": 2},
        ]
    )
    order = [reply["id"] for reply, _ in replies]
    assert order[:2] == ["c", "d"], order
    fast_times = [elapsed for reply, elapsed in replies if reply["id"] in {"c", "d"}]
    assert max(fast_times) < 1.0


def test_malformed_line_reports_error_and_keeps_running():
    proc = subprocess.Popen(
        [sys.executable, "-c", HARNESS, str(HERE / "missing-profile.json"), str(HERE / "Engine"), str(HERE.parent)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    proc.stdin.write("non json\n" + json.dumps({"id": "ok", "op": "fast", "n": 3}) + "\n")
    proc.stdin.flush()
    first, second = json.loads(proc.stdout.readline()), json.loads(proc.stdout.readline())
    proc.stdin.close()
    proc.wait(timeout=10)
    assert first["id"] is None and "error" in first
    assert second == {"id": "ok", "result": {"fast": 3}}
