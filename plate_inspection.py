"""Quality checks for one controlled still image; no live feed or persistence."""
from dataclasses import dataclass
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageOps
from plate_demo import clip_box, readable_size, synthetic_plate

MAX_PIXELS = 25_000_000


@dataclass(frozen=True)
class Quality:
    width: int
    height: int
    contrast: float
    brightness: float
    sharpness: float
    issues: tuple

    @property
    def eligible(self):
        return not self.issues


def load_still(path, authorized=False):
    if not authorized:
        raise PermissionError('Use a synthetic or individually consented test image.')
    p = Path(path)
    if p.suffix.lower() not in ('.jpg', '.jpeg', '.png') or not p.is_file():
        raise ValueError('Select a single local JPG or PNG file.')
    with Image.open(p) as im:
        if im.format not in ('JPEG', 'PNG') or getattr(im, 'n_frames', 1) != 1:
            raise ValueError('Only single-frame JPEG and PNG images are supported.')
        if im.width * im.height > MAX_PIXELS:
            raise ValueError('Image exceeds the 25 megapixel limit.')
        return ImageOps.exif_transpose(im).convert('RGB')


def synthetic_scene():
    """Known synthetic fixture, not a real registration or detector result."""
    scene = Image.new('RGB', (1000, 600), '#343b42')
    plate = synthetic_plate()
    box = (180, 220, 820, 380)
    scene.paste(plate, box[:2])
    return scene, box


def normalize_candidates(image, candidates):
    result = []
    for box, score in candidates:
        if len(box) != 4 or not all(math.isfinite(v) for v in box):
            continue
        b = clip_box(box, image.size)
        if b[2] <= b[0] or b[3] <= b[1]:
            continue
        if score is not None and (not math.isfinite(score) or not 0 <= score <= 1):
            continue
        result.append((b, score))
    return sorted(result, key=lambda c: -1 if c[1] is None else c[1], reverse=True)


def assess(image, box):
    if len(box) != 4 or not all(math.isfinite(v) for v in box):
        raise ValueError('Invalid crop coordinates.')
    box = clip_box(box, image.size)
    w, h = box[2]-box[0], box[3]-box[1]
    if w <= 0 or h <= 0:
        raise ValueError('Empty crop.')
    gray = np.asarray(ImageOps.grayscale(image.crop(box)), dtype=np.float32)
    brightness = float(gray.mean())
    contrast = float(np.percentile(gray, 95) - np.percentile(gray, 5))
    if w >= 3 and h >= 3:
        center = gray[1:-1, 1:-1]
        lap = gray[:-2,1:-1] + gray[2:,1:-1] + gray[1:-1,:-2] + gray[1:-1,2:] - 4*center
        sharpness = float(lap.var())
    else:
        sharpness = 0.0
    issues = []
    if not readable_size(box):
        issues.append('Insufficient original pixels')
    if contrast < 30:
        issues.append('Low contrast')
    if brightness < 35 or brightness > 248:
        issues.append('Extreme average brightness')
    if sharpness < 25:
        issues.append('Low edge detail')
    return Quality(w,h,contrast,brightness,sharpness,tuple(issues))
