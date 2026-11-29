"""Camera-relative environmental cartography; no individual spatial layer."""
from dataclasses import dataclass
from pathlib import Path
import threading
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from integrated_feed import WIDTH, HEIGHT

MODEL = "nvidia/segformer-b0-finetuned-ade-512-512"
REVISION = "489d5cd81a0b59fab9b7ea758d3548ebe99677da"
MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "segformer-b0"
MODEL_FILES = ("config.json", "preprocessor_config.json", "model.safetensors")
INPUT_SIZE = (320, 180)
GRID = (80, 45)
MAX_AGE = 4.0
CPU_INTERVAL = 1.0
GPU_INTERVAL = .5
MIN_FREE_VRAM = 1024 ** 3
PALETTE = (
    ("Unknown", "#e9ece9"),
    ("Buildings", "#c6c1b7"),
    ("Roads / paths", "#ffffff"),
    ("Vegetation", "#b9d8a7"),
    ("Water", "#a8d7ed"),
    ("Terrain", "#ddcfaf"),
    ("Sky", "#d6e4ee"),
    ("Walls / barriers", "#b7aaa0"),
    ("Ground / floors", "#d5d3cb"),
    ("Ceiling / roof", "#c9c9d2"),
)
GROUPS = {
    1: {"building", "house", "skyscraper", "tower", "hovel"},
    2: {"road", "sidewalk", "path", "runway", "street", "dirt track"},
    3: {"tree", "grass", "plant", "field", "flower", "palm", "forest"},
    4: {"water", "sea", "river", "lake", "waterfall", "swimming pool"},
    5: {"earth", "sand", "mountain", "rock", "hill", "land"},
    6: {"sky"},
    7: {"wall", "fence", "railing", "bannister", "column", "pillar"},
    8: {"floor", "ground"},
    9: {"ceiling", "roof"},
}
VEHICLES = {"car", "truck", "bus", "motorcycle", "bicycle", "van",
            "auto rickshaw", "ambulance", "fire engine", "train", "boat", "airplane"}


def group_name(label):
    # ADE20K may use comma-delimited synonyms. Unknowns stay unknown.
    name = str(label).split(",")[0].strip().lower()
    return next((i for i, names in GROUPS.items() if name in names), 0)


def coarse_groups(ids, scores, labels, confidence=.40):
    """Extract only static environmental groups; reject weak and tiny regions."""
    ids, scores = np.asarray(ids), np.asarray(scores)
    if ids.shape != scores.shape or ids.ndim != 2 or not ids.size:
        raise ValueError("Invalid segmentation arrays")
    lookup = np.zeros(ids.shape, np.uint8)
    for idx in np.unique(ids):
        group = group_name(labels.get(int(idx), ""))
        if group:
            lookup[(ids == idx) & np.isfinite(scores) & (scores >= confidence)] = group
    # Area voting avoids nearest-neighbor promotion of unsupported pixels.
    grid = np.zeros((GRID[1], GRID[0]), np.uint8)
    for group in range(1, len(PALETTE)):
        coverage = cv2.resize((lookup == group).astype(np.float32), GRID,
                              interpolation=cv2.INTER_AREA)
        grid[coverage >= .60] = group
    for group in range(1, len(PALETTE)):
        count, components, stats, _ = cv2.connectedComponentsWithStats(
            (grid == group).astype(np.uint8), connectivity=8)
        for i in range(1, count):
            if stats[i, cv2.CC_STAT_AREA] < 6:
                grid[components == i] = 0
    return grid


def region_contours(grid):
    """Simplified environmental outlines, in local image coordinates only."""
    for group in range(1, len(PALETTE)):
        mask = (grid == group).astype(np.uint8)
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            if cv2.contourArea(contour) >= 3:
                polygon = cv2.approxPolyDP(contour, .65, True)
                if len(polygon) >= 3:
                    yield group, polygon.reshape(-1, 2)


def aggregate(result):
    if result is None:
        return None
    labels = [str(d.label).strip().lower() for d in result.detections]
    return labels.count("person"), sum(x in VEHICLES for x in labels)


def compare_environment(grid, result):
    """Whole-frame category corroboration, not a spatial or accuracy check."""
    if result is None:
        return None
    observed = {group_name(d.label) for d in result.detections}
    observed.discard(0)
    present = set(np.unique(grid)) - {0}
    return len(observed & present), len(observed)


def render(grid, counts=None, agreement=None):
    if grid.shape != (GRID[1], GRID[0]) or np.any(grid >= len(PALETTE)) or np.any(grid < 0):
        raise ValueError("Invalid map dimensions or labels")
    canvas = Image.new("RGB", (1280, 720), "#f8f9fa")
    d = ImageDraw.Draw(canvas)
    def font(n):
        try:
            return ImageFont.truetype("arial.ttf", n)
        except OSError:
            return ImageFont.load_default()
    ink, muted = "#273b47", "#65747d"
    d.text((24, 15), "ASTRASENTINEL MAPS", font=font(30), fill=ink)
    d.text((24, 55), "Live camera-relative cartography | Not an overhead or geographic map",
           font=font(17), fill=muted)
    x0, y0, w, h = 24, 100, 960, 540
    colors = np.array([tuple(bytes.fromhex(color[1:])) for _, color in PALETTE], np.uint8)
    # Preserve the actual classified region mask, including unknown holes.
    map_image = Image.fromarray(colors[grid.astype(np.intp)]).resize((w,h), Image.Resampling.NEAREST)
    canvas.paste(map_image, (x0,y0))
    d.rectangle((x0,y0,x0+w-1,y0+h-1),outline="#b7c0bd",width=1)
    for group, polygon in region_contours(grid):
        points = [(x0+int((x+.5)*w/GRID[0]), y0+int((y+.5)*h/GRID[1])) for x,y in polygon]
        edge = {1:"#a9a49b",2:"#bdc5c6",3:"#8eb581",4:"#7ebbd8",
                5:"#c2ad83",6:"#b7ccd9",7:"#9f9185",8:"#bab8ae",9:"#aeb0bd"}[group]
        d.line(points+[points[0]],fill=edge,width=2,joint="curve")
    d.text((1005, 105), "MAP LEGEND", font=font(20), fill=ink)
    for i,(name,color) in enumerate(PALETTE):
        yy=142+i*34
        d.rectangle((1005,yy,1025,yy+20), fill=color, outline="#b6bdc0")
        pct=100*np.count_nonzero(grid==i)/grid.size
        d.text((1035,yy), f"{name} {pct:.0f}%", font=font(16), fill=ink)
    d.text((1005, 499), "LIVE OBSERVATIONS", font=font(19), fill=ink)
    for i, (name, color) in enumerate((("People", "#8459cc"), ("Vehicles", "#c17b27"))):
        yy = 529 + i*37
        d.rounded_rectangle((1005, yy, 1255, yy+32), radius=6,
                            fill="#ffffff", outline="#d3d9dc")
        d.ellipse((1016, yy+10, 1029, yy+23), fill=color)
        d.text((1039, yy+5), name, font=font(18), fill=ink)
        value = "—" if counts is None else str(counts[i])
        d.text((1244, yy+5), value, anchor="ra", font=font(19), fill=color)
    sync = "YOLO unavailable" if counts is None else "Same-frame YOLO"
    d.text((1005, 609), sync, font=font(15), fill=muted)
    if agreement is not None and agreement[1]:
        d.text((1005, 630), f"Shared env. classes: {agreement[0]}/{agreement[1]}", font=font(14), fill=muted)
    coverage=100*np.count_nonzero(grid)/grid.size
    note = ("Low recognized coverage: try a clearer, downward-looking view."
            if coverage < 20 else "Observed surfaces only; outlines are estimated, not surveyed footprints.")
    d.text((24, 658), f"Recognized coverage: {coverage:.0f}% | {note}",
           font=font(17), fill=muted)
    return canvas


def select_device(torch, prefer_cuda=True):
    if not prefer_cuda:
        return "cpu", "CPU requested"
    if not torch.cuda.is_available():
        return "cpu", "CUDA unavailable"
    try:
        free, _ = torch.cuda.mem_get_info(0)
        if free >= MIN_FREE_VRAM:
            return "cuda:0", ""
        return "cpu", "GPU free memory below 1 GiB"
    except RuntimeError:
        return "cpu", "GPU memory query failed"


class Backend:
    def __init__(self, prefer_cuda=True):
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
        self.device, self.fallback_reason = select_device(torch, prefer_cuda)
        if self.device != "cpu":
            try:
                self.model.to(self.device)
            except RuntimeError as exc:
                self.fallback_reason = f"CUDA initialization failed: {type(exc).__name__}"
                self.device = "cpu"
                self.model.cpu()

    @property
    def description(self):
        if self.device.startswith("cuda"):
            return "CUDA:0 FP32 segmentation"
        return "CPU segmentation" + (f" ({self.fallback_reason})" if self.fallback_reason else "")

    @property
    def interval(self):
        return GPU_INTERVAL if self.device.startswith("cuda") else CPU_INTERVAL

    def _predict(self, data):
        frame = Image.frombytes("RGB",(WIDTH,HEIGHT),data).resize(INPUT_SIZE,Image.Resampling.BOX)
        inputs = self.processor(images=frame, size={"height":288,"width":512}, return_tensors="pt")
        inputs = {k:v.to(self.device) for k,v in inputs.items()}
        with self.torch.inference_mode():
            logits = self.model(**inputs).logits
            score, ids = logits.float().softmax(dim=1).max(dim=1)
            ids, score = ids[0].cpu().numpy(), score[0].cpu().numpy()
        return coarse_groups(ids,score,self.labels)

    def predict(self, data):
        if self.device.startswith("cuda"):
            device, reason = select_device(self.torch)
            if device == "cpu":
                self.model.cpu()
                self.device, self.fallback_reason = device, reason
        try:
            return self._predict(data)
        except self.torch.cuda.OutOfMemoryError:
            if self.device == "cpu":
                raise
        self.model.cpu()
        self.device = "cpu"
        self.fallback_reason = "CUDA out of memory; restart console to retry GPU"
        self.torch.cuda.empty_cache()
        return self._predict(data)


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
                grid=backend.predict(data)
                exact=result if matched else None
                image=render(grid,aggregate(exact),compare_environment(grid,exact))
                next_run=now+getattr(backend,"interval",CPU_INTERVAL)
                sample=Sample(attempt,seq,received,image)
                done=time.monotonic()
                valid=current_map(sample,self.feed.snapshot(),done)
                with self.lock:
                    if self.active and self.generation==generation:
                        self.sample=sample if valid else None
                        self.state=(f"{getattr(backend, 'description', 'Semantic segmentation')} | {(done-now)*1000:.0f} ms | {'Same-frame YOLO' if matched else 'YOLO unavailable'}" if valid
                                    else "Map expired / stream changed")
            except Exception as exc:
                failed_generation=generation
                with self.lock:
                    if self.generation==generation:
                        self.sample=None
                        self.state=f"Map unavailable: {type(exc).__name__}: {str(exc)[:180]}. Switch view to retry."
