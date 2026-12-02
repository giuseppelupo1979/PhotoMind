"""Compile a test-only GUI harness with the production window classes, pointing at the built resources."""

import argparse
import os
import plistlib
import subprocess
import tempfile
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("app", type=Path)
p.add_argument("volume", type=Path)
p.add_argument("output", type=Path)
p.add_argument("--tier", choices=["base", "plus"], required=True)
a = p.parse_args()
here = Path(__file__).resolve().parents[1]
a.output.mkdir(exist_ok=True, parents=True)
with tempfile.TemporaryDirectory() as work:
    root = Path(work)
    production = a.app.resolve() / "Contents"
    app = root / "Collaudo PhotoMind.app/Contents"
    mac = app / "MacOS"
    mac.mkdir(parents=True)
    (app / "Resources").symlink_to(production / "Resources", target_is_directory=True)
    info = plistlib.loads((production / "Info.plist").read_bytes())
    info["CFBundleIdentifier"] += ".collaudo"
    (app / "Info.plist").write_bytes(plistlib.dumps(info))
    original = (here / "Sources/main.swift").read_text()
    original = original.replace(
        "application.delegate=delegate;application.run()",
        "application.delegate=delegate; let check=WindowCheck(delegate); check.start(); application.run()",
    )
    (root / "main.swift").write_text(original)
    exe = mac / "PhotoMindStudio"
    subprocess.run(
        [
            "/usr/bin/xcrun",
            "swiftc",
            "-target",
            "arm64-apple-macos14.0",
            "-module-cache-path",
            str(a.output / ".swift"),
            str(root / "main.swift"),
            str(here / "Sources/Engine.swift"),
            str(here / "Sources/Workspace.swift"),
            str(here / "tests/WindowCheck.swift"),
            "-o",
            str(exe),
        ],
        check=True,
    )
    subprocess.run(
        [exe, "--test-profile", root / "profile.json"],
        env={**os.environ, "QA_DISK": str(a.volume.resolve()), "QA_OUTPUT": str(a.output.resolve()), "QA_TIER": a.tier},
        check=True,
        timeout=240,
    )
