"""Build a local 2D image mosaic from authorized, near-nadir static-scene video."""
import argparse
import datetime as dt
import json
import math
from pathlib import Path
import sys

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "recordings" / "map2d" / "sessions"
MAX_CANVAS = 4096


def sample_frames(path, seconds, rate, maximum=30):
    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not math.isfinite(fps) or fps <= 0:
            raise ValueError("Cannot read video or determine frame rate.")
        step = max(1, round(fps / rate))
        i = 0
        yielded = 0
        while i < math.ceil(seconds * fps) and yielded < maximum:
            if not cap.grab():
                break
            if i % step == 0:
                ok, frame = cap.retrieve()
                if not ok:
                    break
                h, w = frame.shape[:2]
                scale = min(1.0, 960 / max(h, w))
                if scale < 1:
                    frame = cv2.resize(frame, (max(1, round(w * scale)),
                                                max(1, round(h * scale))),
                                       interpolation=cv2.INTER_AREA)
                yield i / fps, frame
                yielded += 1
            i += 1
    finally:
        cap.release()


def corners(frame, matrix):
    h, w = frame.shape[:2]
    pts = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float64)
    return pts @ matrix[:2, :2].T + matrix[:2, 2]


def estimate(current, previous, matcher):
    k1, d1 = current
    k2, d2 = previous
    if d1 is None or d2 is None:
        return None
    matches = [pair[0] for pair in matcher.knnMatch(d1, d2, k=2)
               if len(pair) == 2 and pair[0].distance < .75 * pair[1].distance]
    if len(matches) < 25:
        return None
    src = np.float32([k1[m.queryIdx].pt for m in matches])
    dst = np.float32([k2[m.trainIdx].pt for m in matches])
    a, inliers = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC,
                                            ransacReprojThreshold=3.0)
    if a is None or inliers is None or not np.isfinite(a).all():
        return None
    keep = inliers.ravel().astype(bool)
    n = int(keep.sum())
    scale = float(np.linalg.norm(a[:, 0]))
    if n < 20 or n / len(matches) < .45 or not .8 <= scale <= 1.25:
        return None
    # Reject concentrated matches; they do not constrain a whole image well.
    if min(np.ptp(src[keep], axis=0)) < 60:
        return None
    result = np.eye(3)
    result[:2] = a
    return result, n


def bounds(frames):
    pts = np.concatenate([corners(frame, transform) for frame, transform in frames])
    low = np.floor(pts.min(axis=0)).astype(int)
    high = np.ceil(pts.max(axis=0)).astype(int)
    return low, high


def build(samples):
    detector = cv2.ORB_create(nfeatures=2500)
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
    accepted = []
    quality = []
    previous = None
    for timestamp, frame in samples:
        features = detector.detectAndCompute(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), None)
        if not accepted:
            if features[1] is None or len(features[0]) < 25:
                quality.append({"time_s": timestamp, "status": "insufficient_features"})
                continue
            matrix = np.eye(3)
            n = 0
        else:
            result = estimate(features, previous, matcher)
            if result is None:
                quality.append({"time_s": timestamp, "status": "alignment_rejected"})
                continue
            relative, n = result
            matrix = accepted[-1][1] @ relative
            low, high = bounds([*accepted, (frame, matrix)])
            if np.any(high - low > MAX_CANVAS):
                quality.append({"time_s": timestamp, "status": "canvas_limit"})
                break
        accepted.append((frame, matrix))
        previous = features
        quality.append({"time_s": timestamp, "status": "accepted", "inliers": n})
    if len(accepted) < 3:
        raise ValueError("Fewer than three aligned frames. Use overlapping, downward-looking static footage with texture.")
    low, high = bounds(accepted)
    width, height = map(int, high - low)
    if not (0 < width <= MAX_CANVAS and 0 < height <= MAX_CANVAS):
        raise ValueError("Invalid canvas bounds.")
    shift = np.eye(3)
    shift[:2, 2] = -low
    canvas = np.zeros((height, width, 4), dtype=np.uint8)
    for frame, matrix in accepted:
        affine = (shift @ matrix)[:2]
        warped = cv2.warpAffine(frame, affine, (width, height))
        mask = cv2.warpAffine(np.full(frame.shape[:2], 255, np.uint8), affine,
                              (width, height), flags=cv2.INTER_NEAREST)
        # Preserve earlier pixels; add newly observed coverage only.
        new = (mask > 0) & (canvas[:, :, 3] == 0)
        canvas[new, :3] = warped[new]
        canvas[new, 3] = 255
    return canvas, quality


HTML = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AstraSentinel | 2D local map</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101820;color:#e1e9ee;font:15px system-ui}
header,aside{padding:16px 22px;background:#1b2b36}header{display:flex;gap:16px;align-items:center;flex-wrap:wrap}
h1{font-size:20px;margin:0}small{color:#a8bdca}main{overflow:auto;height:65vh;background:repeating-conic-gradient(#263945 0% 25%,#1c2c36 0% 50%) 0 0/24px 24px}
img{display:block;max-width:none}button{padding:7px 12px;color:#e1e9ee;background:#294451;border:1px solid #527184;border-radius:5px;cursor:pointer}
.legend{display:flex;flex-wrap:wrap;gap:20px;align-items:center}.swatch{display:inline-block;width:18px;height:18px;vertical-align:middle;margin-right:8px;border:1px solid #94aab7}
.covered{background:#83a88e}.empty{background:repeating-conic-gradient(#263945 0% 25%,#1c2c36 0% 50%) 0 0/8px 8px}
</style><header><h1>ASTRASENTINEL / 2D MAP</h1><small>LOCAL IMAGE COORDINATES · OFFLINE</small>
<button id="minus">Zoom −</button><button id="plus">Zoom +</button><button id="fit">Fit</button></header>
<main id="viewport"><img id="map" src="mosaic.png" alt="Reconstructed static aerial mosaic"></main>
<aside><strong>Map legend</strong><p class="legend"><span><i class="swatch covered"></i>Observed imagery (natural colors)</span><span><i class="swatch empty"></i>Unobserved area</span></p>
<p id="status"></p><small>No GPS, metric scale, north orientation or AI activity layers verified. Image seams and drift are possible.</small></aside>
<script>
const im=document.getElementById('map'), vp=document.getElementById('viewport');
let zoom=1;function draw(){im.style.width=Math.round(im.naturalWidth*zoom)+'px';document.getElementById('status').textContent='Zoom '+Math.round(zoom*100)+'% · '+im.naturalWidth+' × '+im.naturalHeight+' pixels';}
function fit(){zoom=Math.min(1,vp.clientWidth/im.naturalWidth,vp.clientHeight/im.naturalHeight);draw();}
im.onload=fit;if(im.complete&&im.naturalWidth)fit();
document.getElementById('plus').onclick=()=>{zoom=Math.min(4,zoom*1.25);draw()};
document.getElementById('minus').onclick=()=>{zoom=Math.max(.1,zoom/1.25);draw()};
document.getElementById('fit').onclick=fit;
</script></html>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--video", required=True, type=Path)
    p.add_argument("--seconds", type=float, default=30)
    p.add_argument("--sample-fps", type=float, default=1)
    p.add_argument("--static-test-scene", action="store_true")
    a = p.parse_args()
    if not a.static_test_scene:
        p.error("Confirm authorized static scenery with no identifiable people or plates.")
    if not a.video.is_file() or not 3 <= a.seconds <= 120 or not .25 <= a.sample_fps <= 4:
        p.error("Use an existing video, 3–120 seconds, and 0.25–4 sample fps.")
    try:
        mosaic, quality = build(sample_frames(a.video, a.seconds, a.sample_fps))
        out = OUTPUT / dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        out.mkdir(parents=True)
        if not cv2.imwrite(str(out / "mosaic.png"), mosaic):
            raise OSError("Could not save mosaic")
        report = {"coordinates": "local_pixels", "georeferenced": False,
                  "width": mosaic.shape[1], "height": mosaic.shape[0],
                  "frames": quality,
                  "accepted": sum(x["status"] == "accepted" for x in quality)}
        (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        (out / "map.html").write_text(HTML, encoding="utf-8")
        print(f"Accepted {report['accepted']} of {len(quality)} sampled frames")
        print(f"Map viewer: {out / 'map.html'}")
        print("Local image mosaic only; not a geographically registered orthomosaic.")
    except (ValueError, OSError, cv2.error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
