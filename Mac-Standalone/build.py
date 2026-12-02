#!/usr/bin/env python3
"""Build a relocatable Apple Silicon application. Model weights are first-run assets."""

import argparse
import hashlib
import json
import plistlib
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
NAME = "PhotoMind Studio.app"


def run(*args):
    subprocess.run(args, check=True)


def component(cache, name, spec):
    path = cache / name
    if not path.exists():
        part = path.with_suffix(".partial")
        run(
            "/usr/bin/curl",
            "-q",
            "--fail",
            "--location",
            "--proto",
            "=https",
            "--retry",
            "3",
            "--output",
            part,
            spec["url"],
        )
        if hashlib.file_digest(part.open("rb"), "sha256").hexdigest() != spec["sha256"]:
            part.unlink()
            raise ValueError(f"Firma file errata: {name}")
        part.replace(path)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != spec["sha256"]:
            raise ValueError(f"SHA-256 errato: {name}")
    return path


def build(args):
    cache = args.cache.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    deps = {
        name: component(cache, name, spec) for name, spec in json.loads((HERE / "components.json").read_text()).items()
    }
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output, prefix=".build-") as work:
        staging = Path(work)
        bundle = staging / NAME
        contents = bundle / "Contents"
        r = contents / "Resources"
        mac = contents / "MacOS"
        mac.mkdir(parents=True)
        r.mkdir()
        with tarfile.open(deps["python.tar.gz"]) as archive:
            archive.extractall(r, filter="data")
        pyroot = r / "python"
        site = pyroot / "lib/python3.13/site-packages"
        shutil.rmtree(site)
        source = args.environment.resolve() / "lib/python3.13/site-packages"
        if not (source / "torch").is_dir():
            raise SystemExit("Prepara prima le dipendenze Python 3.13 arm64 con lo script di installazione.")
        shutil.copytree(
            source,
            site,
            symlinks=True,
            ignore=shutil.ignore_patterns(
                "__pycache__", "*.pyc", "__editable__*", "photomind_local*", "pytest", "_pytest", "pip", "pip-*"
            ),
        )
        # No interpreter launchers or pip shims pointing back to the build environment.
        for child in (pyroot / "bin").iterdir():
            if child.name != "python3.13":
                child.unlink()
        shutil.copytree(HERE / "Engine", r / "Engine", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(REPO / "photomind", r / "Engine/photomind", ignore=shutil.ignore_patterns("__pycache__", "web"))
        tools = r / "tools"
        tools.mkdir()
        with tarfile.open(deps["llama.tar.gz"]) as archive:
            chosen = [
                m for m in archive if Path(m.name).name in {"llama-mtmd-cli", "LICENSE"} or m.name.endswith(".dylib")
            ]
            archive.extractall(staging / "vendor", members=chosen, filter="data")
        shutil.copytree(staging / "vendor/llama-b8500", tools / "llama", symlinks=True)
        with zipfile.ZipFile(deps["ffmpeg.whl"]) as z:
            binary = next(n for n in z.namelist() if "/binaries/ffmpeg-macos-" in n)
            (tools / "ffmpeg").write_bytes(z.read(binary))
            (tools / "ffmpeg").chmod(0o755)
            (tools / "LICENSE-imageio-ffmpeg.txt").write_bytes(
                z.read(next(n for n in z.namelist() if n.endswith("/licenses/LICENSE")))
            )
        # The imageio binary is built with --enable-gpl: ship its own licence and configuration.
        version = subprocess.run([tools / "ffmpeg", "-hide_banner", "-version"], capture_output=True, text=True).stdout
        licence = subprocess.run([tools / "ffmpeg", "-hide_banner", "-L"], capture_output=True, text=True).stdout
        (tools / "LICENSE-FFmpeg.txt").write_text(
            "FFmpeg incluso in PhotoMind Studio, usato soltanto per convertire le note vocali in WAV.\n"
            "Binario non modificato dal pacchetto imageio-ffmpeg indicato in components.json.\n"
            "Sorgenti di FFmpeg: https://ffmpeg.org/download.html · https://git.ffmpeg.org/ffmpeg.git\n"
            "Testo della GNU GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html\n\n" + licence + "\n" + version
        )
        shutil.copytree(REPO / "photomind/web", r / "web")
        shutil.copy2(REPO / "docs/STUDIO.md", r / "web/STUDIO.md")
        shutil.copy2(REPO / "LICENSE", r / "LICENSE-PhotoMind.txt")
        guide = r / "Guide"
        guide.mkdir()
        shutil.copy2(HERE / "README.md", guide / "DESKTOP.md")
        for doc in ("MANUALE", "STUDIO"):
            shutil.copy2(REPO / "docs" / (doc + ".md"), guide / (doc + ".md"))
        # Classic local bundle avoids browser-dependent cross-origin module rules on a private URL scheme.
        web = r / "web"
        modules = ["studio-board", "studio-lab", "studio-color", "studio-wall", "studio"]
        joined = []
        for name in modules:
            lines = (web / (name + ".js")).read_text().splitlines()
            joined.append("\n".join(line.removeprefix("export ") for line in lines if not line.startswith("import ")))
        (web / "studio-bundle.js").write_text("(()=>{\n" + "\n".join(joined) + "\n})();")
        html = web / "studio.html"
        html.write_text(
            html.read_text().replace('type="module" src="/assets/studio.js"', 'defer src="/assets/studio-bundle.js"')
        )
        for name in ("studio.html", "index.html", "studio-bundle.js", "app.js"):
            target = web / name
            target.write_text(
                target.read_text()
                .replace("sul P3", "sul disco scelto")
                .replace("su P3", "sul disco scelto")
                .replace("disco P3", "disco scelto")
                .replace("dal P3", "dal disco scelto")
            )
        icon = args.icon.resolve()
        shutil.copy2(icon, r / "PhotoMind.icns")
        plist = {
            "CFBundleIdentifier": "net.giuseppelupo.photomind.studio",
            "CFBundleExecutable": "PhotoMindStudio",
            "CFBundleDisplayName": "PhotoMind Studio",
            "CFBundleName": "PhotoMind Studio",
            "CFBundleShortVersionString": "0.4.1",
            "CFBundleVersion": "5",
            "CFBundlePackageType": "APPL",
            "CFBundleIconFile": "PhotoMind.icns",
            "LSMinimumSystemVersion": "14.0",
            "NSHighResolutionCapable": True,
            "NSMicrophoneUsageDescription": "PhotoMind registra le note vocali che scegli di allegare alle decisioni fotografiche.",
        }
        (contents / "Info.plist").write_bytes(plistlib.dumps(plist))
        run(
            "/usr/bin/xcrun",
            "swiftc",
            "-O",
            "-target",
            "arm64-apple-macos14.0",
            "-module-cache-path",
            cache / "swift-modules",
            *sorted((HERE / "Sources").glob("*.swift")),
            "-o",
            mac / "PhotoMindStudio",
        )
        run("/usr/bin/codesign", "--force", "--sign", "-", bundle)
        run("/usr/bin/codesign", "--verify", "--strict", bundle)
        final = output / NAME
        if final.exists():
            if (
                plistlib.loads((final / "Contents/Info.plist").read_bytes()).get("CFBundleIdentifier")
                != plist["CFBundleIdentifier"]
            ):
                raise RuntimeError("Esiste un altro bundle con lo stesso nome.")
            backup = staging / "old.app"
            final.rename(backup)
            try:
                bundle.rename(final)
            except Exception:
                backup.rename(final)
                raise
        else:
            bundle.rename(final)
        print(final)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, default=HERE / ".build-cache")
    p.add_argument("--environment", type=Path, default=REPO / ".venv")
    p.add_argument("--output", type=Path, default=HERE)
    p.add_argument("--icon", type=Path, default=HERE / "Artwork/PhotoMind.icns")
    build(p.parse_args())
