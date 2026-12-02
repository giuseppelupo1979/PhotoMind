"""Build a local macOS app with a dedicated, embedded multi-resolution icon."""

import plistlib
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "runtime" / "icon-build"
APP = ROOT / "PhotoMind AI.app"
BUILD.mkdir(parents=True, exist_ok=True)
iconset = BUILD / "PhotoMind.iconset"
iconset.mkdir(exist_ok=True)
S = 1024
im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
mask = Image.new("L", (S, S))
ImageDraw.Draw(mask).rounded_rectangle((24, 24, 1000, 1000), radius=232, fill=255)
bg = Image.new("RGBA", (S, S))
px = bg.load()
for y in range(S):
    for x in range(S):
        t = (x + y) / (2 * S)
        px[x, y] = (int(23 * (1 - t) + 8 * t), int(63 * (1 - t) + 26 * t), int(72 * (1 - t) + 37 * t), 255)
im.paste(bg, (0, 0), mask)
d = ImageDraw.Draw(im)
d.rounded_rectangle((154, 216, 870, 810), radius=184, outline=(153, 228, 192), width=45)
d.line([(402, 219), (454, 155), (630, 155), (686, 219)], fill=(190, 244, 208), width=43, joint="curve")
d.ellipse((328, 328, 696, 696), outline=(150, 231, 195), width=46)
d.polygon(
    [(512, 392), (552, 472), (632, 512), (552, 552), (512, 632), (472, 552), (392, 512), (472, 472)],
    fill=(217, 255, 229),
)
d.ellipse((722, 314, 786, 378), fill=(234, 187, 115))
im.save(BUILD / "PhotoMind-1024.png")
for n in [16, 32, 128, 256, 512]:
    im.resize((n, n), Image.Resampling.LANCZOS).save(iconset / f"icon_{n}x{n}.png")
    im.resize((n * 2, n * 2), Image.Resampling.LANCZOS).save(iconset / f"icon_{n}x{n}@2x.png")
resources = APP / "Contents" / "Resources"
resources.mkdir(parents=True, exist_ok=True)
macos = APP / "Contents" / "MacOS"
macos.mkdir(parents=True, exist_ok=True)
subprocess.run(["/usr/bin/iconutil", "-c", "icns", str(iconset), "-o", str(resources / "PhotoMind.icns")], check=True)
plist = {
    "CFBundleName": "PhotoMind AI",
    "CFBundleDisplayName": "PhotoMind AI",
    "CFBundleIdentifier": "net.giuseppelupo.photomind.local",
    "CFBundleVersion": "3",
    "CFBundleShortVersionString": "0.3.0",
    "CFBundlePackageType": "APPL",
    "CFBundleExecutable": "PhotoMind",
    "CFBundleIconFile": "PhotoMind.icns",
    "LSUIElement": True,
    "NSHighResolutionCapable": True,
    "LSMinimumSystemVersion": "14.0",
}
(APP / "Contents" / "Info.plist").write_bytes(plistlib.dumps(plist))
launcher = macos / "PhotoMind"
launcher.write_text(
    '#!/bin/zsh\nset -eu\nAPP_DIR="${0:A:h:h:h}"\nPROJECT_DIR="${APP_DIR:h}"\ncd "$PROJECT_DIR"\nexec "$PROJECT_DIR/.venv/bin/python" -m photomind.launcher\n'
)
launcher.chmod(0o755)
print(APP)
