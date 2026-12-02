"""Perceptual colour search on small sRGB previews. No network or learned model."""

import re
import unicodedata

import cv2
import numpy as np
from PIL import Image

from .studio_vision import pack

# Variants in one family are interchangeable. Separate families must be present together.
FAMILIES = {
    "arancio": ["#ff8800", "#d66c24", "#f5a450"],
    "rosso": ["#d32e34", "#f04b46", "#ad2029"],
    "giallo": ["#ffdc45", "#edbe2c"],
    "oro": ["#eab447", "#c79537"],
    "rosa": ["#e589ac", "#fab3ca", "#d96f8c"],
    "viola": ["#80599a", "#a781bb", "#6d4185"],
    "magenta": ["#ce4089", "#c246a2"],
    "blu": ["#285799", "#2759b9", "#243f77"],
    "azzurro": ["#85bcea", "#61a8d7"],
    "turchese": ["#41aba8", "#55c8bb"],
    "petrolio": ["#256168", "#1f515b"],
    "verde": ["#447c46", "#75a25e", "#31833b"],
    "oliva": ["#84864d", "#a5a35b"],
    "marrone": ["#88573d", "#71462e"],
    "sabbia": ["#c8af87", "#ded0ad"],
    "terracotta": ["#bc644d", "#cf7051"],
    "bianco": ["#f4f3ee"],
    "nero": ["#17191b"],
    "grigio": ["#777777", "#a9a9a9", "#525252"],
}
ALIASES = {
    "arancione": "arancio",
    "arancioni": "arancio",
    "aracio": "arancio",
    "arancio": "arancio",
    "rossi": "rosso",
    "gialli": "giallo",
    "dorato": "oro",
    "dorati": "oro",
    "violetto": "viola",
    "fucsia": "magenta",
    "celeste": "azzurro",
    "azzurri": "azzurro",
    "verdi": "verde",
    "grigi": "grigio",
    "beige": "sabbia",
    "marroni": "marrone",
    "bianchi": "bianco",
    "neri": "nero",
    "aranciate": "arancio",
}
PRESETS = {
    "tramonto": (["oro", "arancio", "rosa", "viola"], [0.22, 0.38, 0.24, 0.16]),
    "mare": (["blu", "azzurro", "turchese"], [0.38, 0.35, 0.27]),
    "bosco": (["verde", "oliva", "marrone"], [0.45, 0.32, 0.23]),
    "terra": (["terracotta", "sabbia", "marrone"], [0.35, 0.38, 0.27]),
    "ora blu": (["blu", "azzurro", "viola"], [0.52, 0.25, 0.23]),
}
# Temperature is an area measurement. Any qualifying hue can cover the whole photo.
TEMPERATURE = {
    "freddi": ["#285799", "#85bcea", "#41aba8"],
    "caldi": ["#d32e34", "#ff8800", "#ffdc45"],
}
COLOUR_NOUNS = {
    "colori",
    "colore",
    "toni",
    "tono",
    "tonalita",
    "tinte",
    "tinta",
    "palette",
    "dominante",
    "dominanti",
    "sfumature",
    "cromie",
}
CONNECTORS = {
    "del",
    "della",
    "di",
    "dell",
    "delle",
    "e",
    "in",
    "a",
    "con",
    "dal",
    "al",
    "i",
    "le",
    "il",
    "la",
    "l",
    "un",
    "una",
    "dai",
    "dei",
}
TEMPERATURE_WORDS = {
    word: group
    for group, words in (
        ("freddi", ("freddo", "fredda", "fredde", "freddi")),
        ("caldi", ("caldo", "calda", "calde", "caldi")),
    )
    for word in words
}


def words_of(text):
    folded = unicodedata.normalize("NFKD", text.casefold())
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return re.findall(r"#[a-f0-9]{6}\b|[a-z0-9]+", folded)


def temperature(words):
    meaningful = [w for w in words if w not in COLOUR_NOUNS | CONNECTORS]
    if len(meaningful) == 1:
        return TEMPERATURE_WORDS.get(meaningful[0])


def is_palette_query(words):
    if temperature(words):
        return True
    content = [word for word in words if word not in COLOUR_NOUNS | CONNECTORS]
    if not content:
        return False
    if content in (["bianco", "nero"], ["nero", "bianco"]):
        return False
    if " ".join(content) in PRESETS:
        return bool(COLOUR_NOUNS.intersection(words))
    return all(ALIASES.get(w, w) in FAMILIES or w.startswith("#") for w in content)


def temperature_pixels(colors, group):
    # OpenCV float HSV expresses hue in degrees and saturation/value between zero and one.
    values = np.asarray(colors, np.float32).reshape(-1, 1, 3) / 255
    hsv = cv2.cvtColor(values, cv2.COLOR_RGB2HSV).reshape(-1, 3)
    hue, saturation, brightness = hsv.T
    chromatic = (saturation >= 0.12) & (brightness * saturation >= 0.06)
    hues = (hue >= 155) & (hue <= 275) if group == "freddi" else (hue >= 335) | (hue <= 65)
    return chromatic & hues


def target_swatches(target):
    if isinstance(target, str):
        colors = TEMPERATURE[target]
        return [{"hex": color, "share": 1 / len(colors)} for color in colors]
    return [{"hex": variants[0], "share": share} for variants, share in target]


RADIUS = 24.0


def rgb(code):
    return [int(code[i : i + 2], 16) for i in (1, 3, 5)]


def lab(colors):
    u = np.array(colors, np.float32).reshape(1, -1, 3) / 255
    return cv2.cvtColor(u, cv2.COLOR_RGB2LAB)[0]


def colour_preview(path, fallback):
    """Existing untagged thumbnails use sRGB. Convert other tagged originals for colour measurements."""
    from .catalog import RAW_EXTENSIONS
    from .imaging import IMAGE_ERRORS, is_srgb, open_image, to_srgb

    if path.suffix.lower() in RAW_EXTENSIONS:
        return fallback()  # LibRaw postprocess uses sRGB output by default.
    try:
        with open_image(path) as original:
            if not is_srgb(original.info.get("icc_profile")):
                original.draft("RGB", (1400, 1400))
                converted, _ = to_srgb(original)
                converted.thumbnail((1400, 1400))
                return converted
    except IMAGE_ERRORS:
        pass
    return fallback()


def sample(image):
    small = image.convert("RGB")
    small.thumbnail((180, 180), Image.Resampling.BOX)
    arr = np.asarray(small).reshape(-1, 3)
    # Pool neighbouring shades. Store each actual bin mean in sRGB and its area.
    q = arr.astype(np.int32) // 16
    keys = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
    counts = np.bincount(keys, minlength=4096)
    occupied = counts > 0
    means = np.stack(
        [np.bincount(keys, weights=arr[:, i], minlength=4096)[occupied] / counts[occupied] for i in range(3)], axis=1
    )
    return {"rgb": np.rint(means).astype(np.uint8), "weights": (counts[occupied] / len(arr)).astype(np.float32)}


def descriptor(image):
    return pack(**sample(image))


def dominant(data, limit=5):
    colors = data["rgb"]
    w = data["weights"]
    values = lab(colors)
    # Pick the most prevalent neighbourhood, then explain the remaining pixels.
    remaining = w.copy()
    centres = []
    while len(centres) < limit and remaining.sum() > 0.015:
        # Seed the next group from occupied bins, refine its mean in perceptual space.
        i = int(np.argmax(remaining))
        dist = np.linalg.norm(values - values[i], axis=1)
        close = (dist <= 20) & (remaining > 0)
        centre = np.average(colors[close], axis=0, weights=remaining[close])
        centres.append(np.rint(centre).astype(int))
        remaining[close] = 0
    dif = np.linalg.norm(values[:, None, :] - lab(centres)[None, :, :], axis=2)
    shares = np.bincount(dif.argmin(axis=1), weights=w, minlength=len(centres))
    return [
        {"hex": "#%02x%02x%02x" % tuple(centres[i]), "share": round(float(shares[i]), 4)}
        for i in np.argsort(-shares)
        if shares[i] >= 0.006
    ]


def target_from_photo(im):
    colors = dominant(sample(im))
    return [([p["hex"]], p["share"]) for p in colors]


def target_from_text(text):
    words = words_of(text)
    group = temperature(words)
    if group:
        return group
    for name, (keys, shares) in PRESETS.items():
        if re.search(r"\b" + name + r"\b", " ".join(words)):
            return [(FAMILIES[k], s) for k, s in zip(keys, shares, strict=True)]
    keys = []
    for word in words:
        key = ALIASES.get(word, word)
        if (key in FAMILIES or key.startswith("#")) and key not in keys:
            keys.append(key)
    if not keys:
        raise ValueError("Scegli un colore, una palette proposta o scrivi un codice esadecimale come #df782b.")
    if len(keys) > 6:
        raise ValueError("Combina fino a sei colori per ricerca.")
    return [(FAMILIES.get(k, [k]), 1 / len(keys)) for k in keys]


def nearest(values, target):
    distances = np.stack(
        [
            np.linalg.norm(values[:, None, :] - lab([rgb(c) for c in variants]), axis=2).min(axis=1)
            for variants, _ in target
        ],
        axis=1,
    )
    return distances.argmin(axis=1), distances.min(axis=1)


def measure(data, target, minimum, require_all=False):
    if isinstance(target, str):
        covered = temperature_pixels(data["rgb"], target)
        coverage = float(data["weights"][covered].sum())
        if not covered.any() or coverage + 1e-6 < minimum:
            return None
        return {"coverage": round(coverage, 4), "score": round(coverage, 5), "families": 1}
    weights = data["weights"]
    groups, distance = nearest(lab(data["rgb"]), target)
    within = distance <= RADIUS
    if not within.any():
        return None
    shares = np.bincount(groups[within], weights=weights[within], minlength=len(target))
    coverage = float(shares.sum())
    if coverage + 1e-6 < minimum:
        return None
    # Pixel areas that account for under 1% of the image cannot establish a second hue.
    represented = shares >= 0.01
    needed = len(target) if require_all else min(2, len(target))
    if int(represented.sum()) < needed:
        return None
    wanted = np.array([v for _, v in target])
    wanted = wanted / wanted.sum()
    balance = float(np.minimum(shares / coverage, wanted).sum())
    closeness = float(np.average(1 - distance[within] / RADIUS, weights=weights[within]))
    score = coverage * (0.4 + 0.6 * balance) * (0.55 + 0.45 * closeness)
    return {"coverage": round(coverage, 4), "score": round(score, 5), "families": int(represented.sum())}


def mask(image, target):
    thumb = image.convert("RGB")
    thumb.thumbnail((560, 560))
    pixels = np.array(thumb)
    if isinstance(target, str):
        keep = temperature_pixels(pixels, target).reshape(pixels.shape[:2])
    else:
        _, distance = nearest(lab(pixels.reshape(-1, 3)), target)
        keep = (distance <= RADIUS).reshape(pixels.shape[:2])
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    pixels[~keep] = (gray[~keep, None] * 0.26).astype(np.uint8)
    return Image.fromarray(pixels)
