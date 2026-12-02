import io
import math
import shutil
import uuid
import wave
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .catalog import image_read


def font(size):
    for path in ("/System/Library/Fonts/Supplemental/Arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def pdf(pages, dpi):
    stream = io.BytesIO()
    pages[0].save(stream, format="PDF", resolution=dpi, save_all=True, append_images=pages[1:])
    return stream.getvalue()


def contact_sheet(project, rows, preview):
    order = getattr(project, project.edition).order
    if not order:
        raise ValueError("Aggiungi almeno una fotografia alla sequenza.")
    pages = []
    for offset in range(0, len(order), 9):
        page = Image.new("RGB", (1240, 1754), "white")
        draw = ImageDraw.Draw(page)
        draw.text((50, 48), project.name, fill="black", font=font(36))
        draw.text(
            (50, 108),
            f"Versione {project.edition.upper()}    ·    {offset // 9 + 1}/{math.ceil(len(order) / 9)}",
            fill="#555555",
            font=font(21),
        )
        for i, ident in enumerate(order[offset : offset + 9]):
            x, y = 48 + i % 3 * 388, 190 + i // 3 * 495
            img = preview(ident)
            img.thumbnail((365, 390))
            page.paste(img, (x + (365 - img.width) // 2, y + (390 - img.height) // 2))
            draw.text(
                (x, y + 405),
                f"{offset + i + 1:02d}   {Path(rows[ident]['path']).name[:26]}",
                fill="black",
                font=font(17),
            )
        pages.append(page)
    return pdf(pages, 150)


def proof(path, print_width, x, y):
    """A4 at 300 dpi. Crop a physical window rather than scaling the full photo to A4."""
    im, _, _ = image_read(Path(path))
    dpi = 300
    page = Image.new("RGB", (2480, 3508), "white")
    ppcm = dpi / 2.54
    ratio = im.width / print_width
    window_w = min(im.width, max(1, round(18 * ratio)))
    window_h = min(im.height, max(1, round(24 * ratio)))
    left = max(0, min(im.width - window_w, round(im.width * x - window_w / 2)))
    top = max(0, min(im.height - window_h, round(im.height * y - window_h / 2)))
    patch = im.crop((left, top, left + window_w, top + window_h))
    patch = patch.resize(
        (max(1, round(window_w / ratio * ppcm)), max(1, round(window_h / ratio * ppcm))), Image.Resampling.LANCZOS
    )
    page.paste(patch, (round(1.5 * ppcm), round(1.5 * ppcm)))
    draw = ImageDraw.Draw(page)
    draw.text(
        (177, 3100),
        f"Larghezza immagine finale {print_width:g} cm · {ratio * 2.54:.0f} ppi",
        font=font(38),
        fill="black",
    )
    draw.text((177, 3180), "Stampa A4 al 100%. La linea deve misurare 10 cm.", font=font(32), fill="black")
    draw.line((177, 3300, 177 + round(10 * ppcm), 3300), fill="black", width=4)
    return pdf([page], dpi)


def timeline(project, rows, storage):
    if not project.decisions:
        raise ValueError("Registra prima una decisione.")
    base = storage.path("studio/exports/" + uuid.uuid4().hex)
    base.mkdir(parents=True)
    try:
        return write_timeline(project, rows, storage, base)
    except Exception:
        shutil.rmtree(base)
        raise


def write_timeline(project, rows, storage, base):
    root = ET.Element("fcpxml", version="1.10")
    res = ET.SubElement(root, "resources")
    ET.SubElement(
        res, "format", id="r1", name="FFVideoFormat1080p25", frameDuration="1/25s", width="1920", height="1080"
    )
    event = ET.SubElement(ET.SubElement(root, "library"), "event", name="PhotoMind")
    seq = ET.SubElement(
        ET.SubElement(event, "project", name=project.name), "sequence", format="r1", tcStart="0s", tcFormat="NDF"
    )
    spine = ET.SubElement(seq, "spine")
    offset = 0

    def times(frames):
        return f"{frames}/25s"

    def asset(path, name, audio_frames=0):
        key = "r" + str(len(res) + 1)
        attrs = {"id": key, "name": name, "start": "0s"}
        if audio_frames:
            attrs.update(hasAudio="1", audioSources="1", audioChannels="1", duration=times(audio_frames))
        else:
            attrs.update(hasVideo="1", format="r1", duration="0s")
        item = ET.SubElement(res, "asset", attrs)
        ET.SubElement(item, "media-rep", kind="original-media", src=path.as_uri())
        return key

    for i, decision in enumerate(project.decisions):
        paths = []
        for label, ident in (("A", decision.before), ("B", decision.after), ("Dettaglio", decision.after)):
            path = Path(rows[ident]["path"])
            img, _, _ = image_read(path)
            if label == "Dettaglio":
                img = img.crop(decision.region.pixels(img.size))
            img.thumbnail((3840, 3840))
            target = base / f"{i + 1:03}_{label}.jpg"
            img.save(target, quality=94)
            paths.append(asset(target, label + " · " + path.name))
        audio_key = None
        frames = 0
        if decision.audio:
            sound = storage.path("studio/media/" + decision.audio + ".wav")
            with wave.open(str(sound)) as wav:
                frames = max(1, math.ceil(wav.getnframes() * 25 / wav.getframerate()))
            audio_key = asset(sound, "Nota vocale", frames)
        # One gap represents one decision; its connected assets share the same local timebase.
        length = max(150, frames)
        block = ET.SubElement(
            spine, "gap", name=f"Decisione {i + 1}", offset=times(offset), start="0s", duration=times(length)
        )
        for j, key in enumerate(paths):
            start = length * j // 3
            end = length * (j + 1) // 3
            ET.SubElement(
                block, "asset-clip", ref=key, lane="1", offset=times(start), start="0s", duration=times(end - start)
            )
        if audio_key:
            ET.SubElement(
                block, "asset-clip", ref=audio_key, lane="-1", offset="0s", start="0s", duration=times(frames)
            )
        ET.SubElement(
            block, "marker", start="0s", duration="1/25s", value=decision.note[:200] or "Decisione", note=decision.note
        )
        offset += length
    seq.set("duration", times(offset))
    data = b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n' + ET.tostring(root, encoding="utf-8")
    (base / "Decisioni.fcpxml").write_bytes(data)
    return data
