"""Conservative routing for the single gallery search field."""

import re
from dataclasses import dataclass
from typing import Literal

from . import chroma

SearchMode = Literal["auto", "scene", "detail", "color"]
DETAIL_NOUNS = {
    "occhi",
    "occhio",
    "sguardo",
    "mano",
    "mani",
    "dita",
    "labbra",
    "bocca",
    "sorriso",
    "rughe",
    "piume",
    "zampe",
    "trama",
    "trame",
    "pupilla",
    "pupille",
    "iride",
    "iridi",
    "ciglia",
}
REQUEST_PREFIX = re.compile(
    r"^(?:(?:mostrami|trova(?:mi)?|cerca)\s+)?"
    r"(?:(?:tutte|tutti|le|gli|delle|degli)\s+)*(?:foto(?:grafie)?|immagini|scatti)\s+"
    r"(?:con\s+(?:(?:i|le|la)\s+)?|(?:dai|dalle|nei|nelle|di|a|in)\s+)",
    re.I,
)
DETAIL_PREFIX = re.compile(
    r"^(?:(?:un |il )?dettaglio|particolare)\s+(?:(?:di|del|della|delle|dei|degli)\s+|dell['’])?", re.I
)
COLOUR_SUFFIX = re.compile(
    r"^(.+?)\s+(?:con(?: i| le| la)?|dai|dalle|nei|nelle|in|a)\s+"
    r"((?:colori|toni|tonalità|tinte|palette|sfumature)\s+.+)$",
    re.I,
)


@dataclass(frozen=True)
class Intent:
    kind: str
    text: str
    palette: str = ""


def interpret(query, mode="auto"):
    text = " ".join(query.split())
    if mode != "auto":
        return Intent(mode, text)
    text = REQUEST_PREFIX.sub("", text, count=1) or text
    words = chroma.words_of(text)
    if chroma.is_palette_query(words):
        return Intent("color", text)
    mixed = COLOUR_SUFFIX.fullmatch(text)
    if mixed and chroma.is_palette_query(chroma.words_of(mixed[2])):
        return Intent("mixed", mixed[1], mixed[2])
    feature = DETAIL_PREFIX.match(text)
    if feature and text[feature.end() :]:
        return Intent("detail", text[feature.end() :])
    meaningful = [word for word in words if word not in {"gli", "le", "la", "il", "un", "una", "i", "l"}]
    if meaningful and meaningful[0] in DETAIL_NOUNS:
        return Intent("detail", text)
    return Intent("scene", text)


def query_key(text):
    return " ".join(text.casefold().split())
