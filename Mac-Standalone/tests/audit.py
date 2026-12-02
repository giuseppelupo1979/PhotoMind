"""Audit bundle contents and dynamic dependencies for leaks from the build machine."""

import collections
import struct
import subprocess
import sys
from pathlib import Path

app = Path(sys.argv[1]).resolve()
binaries = []
violations = []
minimum = collections.Counter()
for f in app.rglob("*"):
    if f.is_symlink() and not f.resolve().is_relative_to(app):
        violations.append(("link esterno", f))
    if not f.is_file() or f.is_symlink():
        continue
    if f.suffix in {".safetensors", ".gguf"}:
        violations.append(("pesi incorporati", f))
    with f.open("rb") as h:
        magic = h.read(4)
        if magic not in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
            continue
        binaries.append(f)
        if magic == b"\xcf\xfa\xed\xfe":
            h.seek(16)
            ncmd = struct.unpack("<I", h.read(4))[0]
            h.seek(32)
            for _ in range(ncmd):
                cmd, size = struct.unpack("<II", h.read(8))
                data = h.read(size - 8)
                if cmd == 0x32 and len(data) >= 8:
                    v = struct.unpack_from("<I", data, 4)[0]
                    minimum[(v >> 16, (v >> 8) & 255)] += 1
for offset in range(0, len(binaries), 60):
    lines = subprocess.check_output(
        ["/usr/bin/otool", "-arch", "arm64", "-l", *binaries[offset : offset + 60]], text=True
    ).splitlines()
    current = ""
    cmd = ""
    for line in lines:
        if line.startswith("/"):
            current = line
        fields = line.strip().split(maxsplit=1)
        if len(fields) != 2:
            continue
        if fields[0] == "cmd":
            cmd = fields[1]
        if fields[0] == "name" and cmd in {
            "LC_LOAD_DYLIB",
            "LC_LOAD_WEAK_DYLIB",
            "LC_REEXPORT_DYLIB",
            "LC_LOAD_UPWARD_DYLIB",
        }:
            lib = fields[1].split(" (offset")[0]
            if lib.startswith("/") and not lib.startswith(("/usr/lib/", "/System/Library/")):
                violations.append((current, lib))
print("Mach-O:", len(binaries), "minimi dichiarati:", sorted(minimum.items()), "problemi:", len(violations))
for x in violations[:20]:
    print(*x)
sys.exit(bool(violations))
