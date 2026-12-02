"""Shared image decoding rules: codecs, size limits and conversion to sRGB."""

import io
from functools import cache

from PIL import Image, ImageCms, ImageOps

# Pillow raises DecompressionBombError (an Exception, not an OSError) above its pixel limit.
# Every reader of originals must treat it as an unreadable file, never as a crash.
IMAGE_ERRORS = (OSError, ValueError, SyntaxError, Image.DecompressionBombError, ImageCms.PyCMSError)
SRGB_NAMES = {"srgb", "srgb iec61966-2.1", "srgb built-in", "srgb iec61966-2-1"}


@cache
def register_codecs():
    """Register HEIF/HEIC once per process, whichever reader runs first."""
    from pillow_heif import register_heif_opener

    register_heif_opener()
    return True


def open_image(source):
    """Open a path or bytes with every supported codec registered."""
    register_codecs()
    if isinstance(source, (bytes, bytearray)):
        source = io.BytesIO(source)
    return Image.open(source)


def is_srgb(profile_bytes):
    if not profile_bytes:
        return True
    try:
        profile = ImageCms.ImageCmsProfile(io.BytesIO(profile_bytes))
        return ImageCms.getProfileDescription(profile).strip().lower() in SRGB_NAMES
    except (OSError, ValueError, ImageCms.PyCMSError):
        # An unreadable profile cannot be honoured. Treat the pixels as sRGB, as browsers do.
        return True


def to_srgb(image):
    """Orient and convert to 8-bit sRGB. Returns (image, converted_from_another_profile)."""
    profile = image.info.get("icc_profile")
    oriented = ImageOps.exif_transpose(image)
    if profile and not is_srgb(profile):
        try:
            source = ImageCms.ImageCmsProfile(io.BytesIO(profile))
            if oriented.mode not in ("RGB", "CMYK", "L"):
                oriented = oriented.convert("RGB")
            converted = ImageCms.profileToProfile(
                oriented,
                source,
                ImageCms.createProfile("sRGB"),
                renderingIntent=ImageCms.Intent.PERCEPTUAL,
                outputMode="RGB",
            )
            return converted, True
        except (OSError, ValueError, ImageCms.PyCMSError):
            pass
    return oriented.convert("RGB"), False
