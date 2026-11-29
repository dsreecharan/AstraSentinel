"""Coarse, camera-relative environmental semantic map, no individual spatial layer."""
from dataclasses import dataclass
from pathlib import Path
import threading
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from integrated_feed import WIDTH, HEIGHT

MODEL = "nvidia/segformer-b0-finetuned-ade-512-512"
REVISION = "489d5cd81a0b59fab9b7ea758d3548ebe99677da"
MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "segformer-b0"
MODEL_FILES = ("config.json", "preprocessor_config.json", "model.safetensors")
INPUT_SIZE = (160, 90)
GRID = (16, 9)
MAX_AGE = 4.0
INTERVAL = 1.0
PALETTE = (
    ("Unknown", "#263440"),
    ("Buildings", "#c3a477"),
    ("Roads / paths", "#8995a1"),
    ("Vegetation", "#31956b"),
    ("Water", "#378ad3"),
    ("Terrain", "#a58962"),
    ("Sky", "#657d9f"),
)
GROUPS = {
    1: {"building", "house", "skyscraper", "wall", "bridge", "tower"},
    2: {"road", "sidewalk", "path", "runway"},
    3: {"tree", "grass", "plant", "field", "flower", "palm"},
    4: {"water", "sea", "river", "lake", "waterfall"},
    5: {"earth", "sand", "mountain", "rock", "hill", "land"},
    6: {"sky"},
}
VEHICLES = {"car", "truck", "bus", "motorcycle", "bicycle", "van",
            "auto rickshaw", "ambulance", "fire engine", "train", "boat", "airplane"}


def group_name(label):
    # ADE20K may use comma-delimited synonyms. Unknowns stay unknown.
    name = str(label).split(",")[0].strip().lower()
    return next((i for i, names in GROUPS.items() if name in names), 0)


def coarse_groups(ids, scores, labels, confidence=.45):
    """Only environmental labels; no person/vehicle geometry in output."""
    ids, scores = np.asarray(ids), np.asarray(scores)
    if ids.shape != scores.shape or ids.ndim != 2:
        raise ValueError("Invalid segmentation arrays")
    lookup = np.zeros(ids.shape, np.uint8)
    for idx in np.unique(ids):
        lookup[(ids == idx) & np.isfinite(scores) & (scores >= confidence)] = group_name(labels.get(int(idx), ""))
    # Output coarse cells; majority of all pixels, not only known pixels.
    grid = np.zeros((GRID[1], GRID[0]), np.uint8)
    for y, rows in enumerate(np.array_split(lookup, GRID[1], axis=0)):
        for x, cell in enumerate(np.array_split(rows, GRID[0], axis=1)):
            if cell.size:
                counts = np.bincount(cell.ravel(), minlength=len(PALETTE))
                best = int(counts.argmax())
                if counts[best] >= .6 * cell.size:
                    grid[y, x] = best
    return grid


def aggregate(result):
    if result is None:
        return None
    labels = [str(d.label).strip().lower() for d in result.detections]
    return labels.count("person"), sum(x in VEHICLES for x in labels)


def render(grid, counts=None):
    if grid.shape != (GRID[1], GRID[0]):
        raise ValueError("Invalid map dimensions")
    canvas = Image.new("RGB", (1280, 720), "#101820")
    d = ImageDraw.Draw(canvas)
    def font(n):
        try:
            return ImageFont.truetype("arial.ttf", n)
        except OSError:
            return ImageFont.load_default()
    d.text((24, 16), "ASTRASENTINEL / LIVE 2D SEMANTIC MAP", font=font(29), fill="#edf4fa")
    d.text((24, 57), "Camera-relative environmental estimates | No GPS or overhead rectification",
           font=font(17), fill="#a8baca")
    x0,y0,w,h = 24,100,960,540
    for y in range(GRID[1]):
        for x in range(GRID[0]):
            i = int(grid[y,x])
            d.rectangle((x0+x*60,y0+y*60,x0+x*60+59,y0+y*60+59),
                        fill=PALETTE[i][1], outline="#19252d")
    d.text((1005, 105), "MAP LEGEND", font=font(20), fill="#edf4fa")
    for i,(name,color) in enumerate(PALETTE):
        yy=151+i*47
        d.rectangle((1005,yy,1025,yy+20), fill=color)
        pct=100*np.count_nonzero(grid==i)/grid.size
        d.text((1035,yy), f"{name}  {pct:.0f}%", font=font(17), fill="#d7e3eb")
    d.text((1005, 505), "FRAME TOTALS", font=font(20), fill="#edf4fa")
    lines = ("YOLO not available",) if counts is None else (
        f"People: {counts[0]}", f"Vehicles: {counts[1]}")
    for i,line in enumerate(lines):
        d.text((1005,543+i*30),line,font=font(18),fill="#d7e3eb")
    d.text((24, 661), "Coarse semantic cells; uncertain and unsupported categories remain unknown.",
           font=font(18), fill="#a8baca")
    return canvas


class Backend:
    def __init__(self):
        import torch
        from transformers import SegformerImageProcessor, SegformerForSemanticSegmentation
        missing = [name for name in MODEL_FILES if not (MODEL_DIR / name).is_file()]
        if missing:
            raise FileNotFoundError("Missing local SegFormer files: " + ", ".join(missing) + ". Run python -m mapping2d.setup_model")
        self.torch = torch
        self.processor = SegformerImageProcessor.from_pretrained(
            str(MODEL_DIR), local_files_only=True)
        self.model = SegformerForSemanticSegmentation.from_pretrained(
            str(MODEL_DIR), local_files_only=True, use_safetensors=True).eval().cpu()
        self.labels = {int(k):v for k,v in self.model.config.id2label.items()}

    def predict(self, data):
        # Reduce resolution before inference; never render original pixels.
        frame = Image.frombytes("RGB",(WIDTH,HEIGHT),data).resize(INPUT_SIZE,Image.Resampling.BOX)
        inputs = self.processor(images=frame, return_tensors="pt")
        with self.torch.inference_mode():
            logits = self.model(**inputs).logits
            score, ids = logits.softmax(dim=1).max(dim=1)
        return coarse_groups(ids[0].numpy(),score[0].numpy(),self.labels)


@dataclass(frozen=True)
class Sample:
    attempt: int
    sequence: int
    received: float
    image: Image.Image


def current_map(sample, raw, now):
    return (sample is not None and raw[0]=="Live" and raw[2] is not None
            and raw[4]==sample.attempt and raw[2].sequence>=sample.sequence
            and 0<=now-raw[2].received<=1 and 0<=now-sample.received<=MAX_AGE)


class SemanticWorker:
    def __init__(self, feed, detector, backend_factory=Backend):
        self.feed, self.detector = feed, detector
        self.backend_factory = backend_factory
        self.lock = threading.Lock()
        self.active = False
        self.closed = False
        self.generation = 0
        self.state = "Select 2D map"
        self.sample = None
        self.thread = None

    def enable(self, value):
        with self.lock:
            if self.closed or self.active == value:
                return
            self.active = value
            self.generation += 1
            self.sample = None
            self.state = "Loading / waiting for video" if value else "Paused"
            if value and (self.thread is None or not self.thread.is_alive()):
                self.thread = threading.Thread(target=self.loop,daemon=True)
                self.thread.start()

    def snapshot(self):
        with self.lock:
            return self.state,self.sample

    def close(self):
        with self.lock:
            self.closed=True
            self.active=False
            self.sample=None

    def loop(self):
        backend=None
        last=None
        next_run=0.
        failed_generation=None
        while True:
            with self.lock:
                active,closed,generation=self.active,self.closed,self.generation
            if closed:
                return
            if not active or failed_generation==generation or time.monotonic()<next_run:
                time.sleep(.1)
                continue
            try:
                if backend is None:
                    backend=self.backend_factory()
                raw=self.feed.snapshot()
                now=time.monotonic()
                frame=raw[2]
                if raw[0]!="Live" or frame is None or not 0<=now-frame.received<=1:
                    with self.lock:
                        if self.generation==generation:
                            self.sample=None; self.state="Waiting for fresh RTMP video"
                    time.sleep(.1)
                    continue
                attempt=raw[4]
                ai,_,result=self.detector.snapshot()
                matched=(ai=="Detecting" and result is not None and result.attempt==attempt
                         and result.sequence<=frame.sequence and 0<=now-result.received<=1
                         and result.frame_data is not None)
                seq,received,data=(result.sequence,result.received,result.frame_data) if matched else (
                    frame.sequence,frame.received,frame.data)
                key=(generation,attempt,seq)
                if key==last:
                    time.sleep(.1)
                    continue
                last=key
                next_run=now+INTERVAL
                image=render(backend.predict(data),aggregate(result) if matched else None)
                sample=Sample(attempt,seq,received,image)
                done=time.monotonic()
                valid=current_map(sample,self.feed.snapshot(),done)
                with self.lock:
                    if self.active and self.generation==generation:
                        self.sample=sample if valid else None
                        self.state=(f"CPU segmentation | {(done-now)*1000:.0f} ms" if valid
                                    else "Map expired / stream changed")
            except Exception as exc:
                failed_generation=generation
                with self.lock:
                    if self.generation==generation:
                        self.sample=None
                        self.state=f"Map unavailable: {type(exc).__name__}: {str(exc)[:180]}. Switch view to retry."
