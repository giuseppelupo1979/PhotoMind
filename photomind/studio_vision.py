"""Local verification of photographic evidence: regional embeddings and geometric registration."""

import io

import cv2
import numpy as np
from PIL import ImageOps

from .studio_state import Region


def pack(**arrays):
    buf = io.BytesIO()
    np.savez_compressed(buf, **arrays)
    return buf.getvalue()


def jpeg(image):
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def boxes(size):
    w, h = size
    result = [Region()]
    # Overlapping regions cover the edges as well as a subject near the centre.
    for scale in (0.65, 0.36):
        nx, ny = (4, 3) if w / h > 1.8 else (3, 4) if h / w > 1.8 else (3, 3)
        for y in np.linspace(0, 1 - scale, ny):
            for x in np.linspace(0, 1 - scale, nx):
                result.append(Region(x=x, y=y, w=scale, h=scale))
    return result


def normalized(vals):
    arr = np.asarray(vals, np.float32)
    return arr / max(float(np.linalg.norm(arr)), 1e-8)


def appearance(image):
    gray = np.asarray(ImageOps.grayscale(image).resize((48, 48)), dtype=np.float32) / 255
    # Compare distribution of local edge orientations and spatial light, independently.
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1)
    angle = (np.arctan2(gy, gx) + np.pi) % np.pi
    magnitude = np.hypot(gx, gy)
    hist = []
    for yy in (0, 24):
        for xx in (0, 24):
            sl = np.s_[yy : yy + 24, xx : xx + 24]
            hist.extend(np.histogram(angle[sl], 8, (0, np.pi), weights=magnitude[sl])[0])
    light = cv2.resize(gray, (5, 5), interpolation=cv2.INTER_AREA).flatten()
    return normalized(hist), normalized(np.r_[light, 1 - light])


def region_data(image, enc):
    regions = boxes(image.size)
    crops = [image.crop(b.pixels(image.size)) for b in regions]
    vectors = np.concatenate([enc.images(crops[i : i + 6]) for i in range(0, len(crops), 6)])
    styles = [appearance(c) for c in crops]
    return pack(
        semantic=vectors,
        geometry=np.stack([s[0] for s in styles]),
        light=np.stack([s[1] for s in styles]),
        boxes=np.asarray([[b.x, b.y, b.w, b.h] for b in regions], np.float32),
    )


def features(image):
    copy = ImageOps.grayscale(image)
    copy.thumbnail((1050, 1050))
    detector = cv2.SIFT_create(nfeatures=1200)
    points, desc = detector.detectAndCompute(np.asarray(copy), None)
    xy = np.array([p.pt for p in points], np.float32).reshape(-1, 2)
    return pack(xy=xy, desc=desc if desc is not None else np.zeros((0, 128), np.float32), size=np.array(copy.size))


def unpack(data):
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


def register(query, candidate):
    """Estimate query → candidate in normalized coordinates. Reject ungrounded transforms."""
    if min(len(query["desc"]), len(candidate["desc"])) < 10:
        return None
    pairs = cv2.BFMatcher().knnMatch(query["desc"], candidate["desc"], k=2)
    good = [pair[0] for pair in pairs if len(pair) == 2 and pair[0].distance < 0.72 * pair[1].distance]
    if len(good) < 10:
        return None
    src = np.float32([query["xy"][m.queryIdx] for m in good])
    dst = np.float32([candidate["xy"][m.trainIdx] for m in good])
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 3.0)
    if H is None or mask is None:
        return None
    keep = mask.ravel().astype(bool)
    count = int(keep.sum())
    if count < 10 or count / len(good) < 0.24:
        return None
    qsize, csize = query["size"], candidate["size"]
    coverage = cv2.contourArea(cv2.convexHull(src[keep])) / float(np.prod(qsize))
    if coverage < 0.027:
        return None
    M = np.diag([1 / csize[0], 1 / csize[1], 1.0]) @ H @ np.diag([*qsize, 1.0])
    corners = cv2.perspectiveTransform(np.float32([[[0, 0], [1, 0], [1, 1], [0, 1]]]), M)[0]
    if not np.isfinite(corners).all() or not cv2.isContourConvex(corners) or max(abs(corners.flatten())) > 8:
        return None
    area = cv2.contourArea(corners, oriented=True)
    if not 0.003 < area < 20:
        return None
    support = np.where(keep)[0][:: max(1, count // 10)][:10]
    return {
        "inliers": count,
        "coverage": round(coverage, 3),
        "polygon": corners.tolist(),
        "matrix": (M / M[2, 2]).tolist(),
        "evidence": [[*(src[i] / qsize), *(dst[i] / csize)] for i in support],
        "strength": round(count * np.sqrt(coverage) * (count / len(good)), 3),
    }
