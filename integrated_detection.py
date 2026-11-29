"""Optional YOLO inference on the existing Flight Monitor latest-frame feed.
No second RTMP connection, no identity recognition, no recording.
"""
from dataclasses import dataclass, replace
from collections import Counter
import threading
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from integrated_feed import WIDTH, HEIGHT

ROOT = Path(__file__).resolve().parent
from perception_profiles import ROAD_CLASSES, WORLD_PROFILE, FUSION_PROFILE, WORLD_MODEL, WORLD_PROMPTS, class_ids, model_for_profile, fps_for_profile
from perception_fusion import Cadence, fuse
from custom_pt import CUSTOM_PT, CUSTOM_PROFILE, validated_names
from open_images_pt import OIV7_MODEL, oiv7_names

@dataclass(frozen=True)
class Settings:
    model: str = 'yolo11s.pt'
    device: str = 'CUDA GPU'
    confidence: float = 0.30
    imgsz: int = 960
    max_fps: int = 30
    category: str = 'People + vehicles'
    half: bool = False

@dataclass(frozen=True)
class Detection:
    box: tuple
    label: str
    confidence: float
    source: str = ''

@dataclass(frozen=True)
class Result:
    sequence: int
    attempt: int
    received: float
    image: Image.Image
    detections: tuple
    elapsed_ms: float
    rate: float
    model_times: tuple = ()
    secondary_state: str = ''
    frame_data: bytes | None = None


def annotate(frame, detections):
    img = Image.frombytes('RGB', (WIDTH, HEIGHT), frame.data)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype('arial.ttf', 19)
    except OSError:
        try: font = ImageFont.truetype('DejaVuSans.ttf', 19)
        except OSError: font = ImageFont.load_default()
    for d in detections:
        x1,y1,x2,y2 = (round(v) for v in d.box)
        x1,x2 = max(0,min(WIDTH-1,x1)),max(0,min(WIDTH-1,x2))
        y1,y2 = max(0,min(HEIGHT-1,y1)),max(0,min(HEIGHT-1,y2))
        color = '#54e6a6' if d.label == 'person' else '#65baff' if d.label in ROAD_CLASSES else '#ff826e' if d.label in ('fire','smoke','road debris','fallen tree','flooded road') else '#f4bc71'
        draw.rectangle((x1,y1,x2,y2), outline=color, width=3)
        label = f'{d.label} {d.confidence:.0%}' + (f' [{d.source}]' if d.source else '')
        left,top,right,bottom = draw.textbbox((0,0),label,font=font)
        tw,th = right-left+10,bottom-top+8
        lx = min(x1,max(0,WIDTH-tw)); ly = max(0,y1-th)
        draw.rectangle((lx,ly,min(WIDTH-1,lx+tw),min(HEIGHT-1,ly+th)),fill=color)
        draw.text((lx+5,ly+4-top),label,fill='#10151e',font=font)
    return img


class YoloBackend:
    def __init__(self, config):
        import torch
        from ultralytics import YOLO
        self.cfg = config
        self.model_times = ()
        self.secondary_state = ''
        cuda = torch.cuda.is_available()
        if config.device == 'CUDA GPU' and not cuda:
            raise RuntimeError('CUDA unavailable in this Python environment. Check NVIDIA driver and CUDA-enabled PyTorch, or select CPU.')
        self.device = 0 if cuda and config.device != 'CPU' else 'cpu'
        self.description = ('CUDA: '+torch.cuda.get_device_name(0)) if self.device == 0 else 'CPU (no CUDA acceleration)'
        self.custom = config.model == CUSTOM_PT
        self.oiv7 = config.model == OIV7_MODEL
        if (self.custom or self.oiv7) and config.category != CUSTOM_PROFILE:
            raise ValueError('Select People + vehicles for the local checkpoint.')
        # Local weights are preferred. The custom file must exist locally.
        model_name = model_for_profile(config.model, config.category)
        local = ROOT / model_name
        if (self.custom or self.oiv7) and not local.is_file():
            raise FileNotFoundError(f'Place {model_name} in {ROOT}')
        source = str(local) if local.is_file() else model_name
        self.experimental = config.category == WORLD_PROFILE
        if self.experimental:
            from ultralytics import YOLOWorld
            self.model = YOLOWorld(source)
            self.model.set_classes(list(WORLD_PROMPTS))
            self.classes = None
        else:
            self.model = YOLO(source)
            if self.custom:
                if self.model.task != 'detect':
                    raise ValueError('trained.pt must be an Ultralytics detection checkpoint.')
                self.custom_names = validated_names(self.model.names)
                self.classes = list(self.custom_names)
                self.description += ' | Custom PT'
            elif self.oiv7:
                if self.model.task != 'detect':
                    raise ValueError('Open Images V7 must be a detection checkpoint.')
                self.oiv7_names = oiv7_names(self.model.names)
                self.classes = list(self.oiv7_names)
                self.description += ' | Open Images V7'
            else:
                self.classes = class_ids(self.model.names, config.category)
        self.description += ' | Experimental World' if self.experimental else ''

    def predict(self, frame):
        import numpy as np
        # FFmpeg produces RGB. Ultralytics ndarray input expects BGR.
        rgb = np.frombuffer(frame.data,dtype=np.uint8).reshape(HEIGHT,WIDTH,3)
        bgr = np.ascontiguousarray(rgb[:,:,::-1])
        kwargs = dict(source=bgr, device=self.device, imgsz=self.cfg.imgsz,
                      conf=self.cfg.confidence, iou=0.5, max_det=100, verbose=False,
                      save=False, classes=self.classes, half=self.cfg.half and self.device == 0)
        # FP32 baseline; optional FP16 is explicit and CUDA-only.
        start = time.perf_counter()
        r = self.model.predict(**kwargs)[0]
        actual = str(self.model.predictor.device)
        if self.device == 0 and not actual.startswith('cuda'):
            raise RuntimeError(f'Requested CUDA but active predictor is {actual}')
        self.description = f'{actual} | {"FP16" if self.cfg.half and self.device == 0 else "FP32"}' + (' | Experimental World' if self.experimental else '')
        source = 'Open Images V7' if self.oiv7 else 'Custom PT' if self.custom else 'World' if self.experimental else 'COCO'
        if self.custom:
            if validated_names(r.names) != self.custom_names:
                raise RuntimeError('Custom checkpoint class metadata changed during inference.')
            self.description += ' | Custom PT'
        if self.oiv7:
            if oiv7_names(r.names) != self.oiv7_names:
                raise RuntimeError('Open Images V7 class metadata changed during inference.')
            self.description += ' | Open Images V7'
        if r.boxes is None:
            self.model_times = ((source,(time.perf_counter()-start)*1000),)
            return ()
        boxes = r.boxes.xyxy.detach().cpu().tolist()
        scores = r.boxes.conf.detach().cpu().tolist()
        classes = r.boxes.cls.detach().cpu().tolist()
        if self.custom and any(c != int(c) or int(c) not in self.custom_names for c in classes):
            raise RuntimeError('Custom checkpoint returned an unexpected class index.')
        if self.oiv7 and any(c != int(c) or int(c) not in self.oiv7_names for c in classes):
            raise RuntimeError('Open Images V7 returned an out-of-profile class.')
        names = self.oiv7_names if self.oiv7 else r.names
        detections = tuple(Detection(tuple(b),str(names[int(c)]),float(s),source) for b,s,c in zip(boxes,scores,classes))
        self.model_times = ((source,(time.perf_counter()-start)*1000),)
        return detections


class FusionBackend:
    """Both models run serially in the existing inference worker.

    Secondary detections only appear on frames on which World actually ran.
    Failures in the secondary model preserve primary output and are visible.
    """
    def __init__(self, config, factory=YoloBackend, clock=time.monotonic):
        self.primary = factory(replace(config, category='Public safety objects'))
        self.secondary = None
        self.clock = clock
        self.cadence = Cadence(min(5, max(1, config.max_fps)))
        self.secondary_error = ''
        self.model_times = ()
        self.secondary_state = ''
        try:
            self.secondary = factory(replace(config, model=WORLD_MODEL,
                category=WORLD_PROFILE, half=False, imgsz=min(config.imgsz, 960)))
        except Exception as exc:
            self.secondary_error = f'{type(exc).__name__}: {exc}'
        self.description = self.primary.description + ' | Combined'

    def predict(self, frame):
        primary = tuple(self.primary.predict(frame))
        self.model_times = tuple(getattr(self.primary, 'model_times', ()))
        secondary = ()
        if self.secondary_error:
            self.secondary_state = 'World unavailable: ' + self.secondary_error
        elif self.cadence.due(self.clock()):
            try:
                secondary = tuple(self.secondary.predict(frame))
                self.model_times += tuple(getattr(self.secondary, 'model_times', ()))
                self.secondary_state = 'World ran on this frame'
            except Exception as exc:
                self.secondary_error = f'{type(exc).__name__}: {exc}'
                self.secondary = None
                self.secondary_state = 'World unavailable: ' + self.secondary_error
        else:
            self.secondary_state = 'World not scheduled on this frame'
        self.description = self.primary.description + ' | Combined' + (' (COCO only)' if self.secondary_error else '')
        return fuse(primary, secondary)


def build_backend(config):
    if config.model in (CUSTOM_PT,OIV7_MODEL) and config.category != CUSTOM_PROFILE:
        raise ValueError('Select People + vehicles for the local checkpoint.')
    return FusionBackend(config) if config.category == FUSION_PROFILE else YoloBackend(config)


class Detector:
    def __init__(self, feed, backend_factory=build_backend):
        self.feed=feed; self.backend_factory=backend_factory
        self.lock=threading.Lock(); self.stop_event=threading.Event()
        self.thread=None; self.result=None; self.status='Idle'; self.device='—'

    def snapshot(self):
        with self.lock: return self.status,self.device,self.result

    def _set(self, status, device=None, clear=False):
        with self.lock:
            self.status=status
            if device is not None: self.device=device
            if clear: self.result=None

    def start(self, config):
        if self.thread and self.thread.is_alive(): return False
        self.stop_event=threading.Event()
        self._set('Loading model (first launch may download weights)…','—',True)
        self.thread=threading.Thread(target=self._run,args=(config,),daemon=True)
        self.thread.start(); return True

    def stop(self):
        self.stop_event.set(); self._set('Stopping…',clear=True)

    def _run(self, config):
        try:
            backend=self.backend_factory(config)
            self._set('Waiting for fresh video',backend.description,True)
            last=-1; next_run=0.; prev_done=None
            while not self.stop_event.is_set():
                now=time.monotonic()
                state,_,frame,_,attempt,*_=self.feed.snapshot()
                if state!='Live' or frame is None or now-frame.received>2:
                    self._set('Waiting for fresh live video',clear=True)
                    self.stop_event.wait(.08); continue
                if frame.sequence==last or now<next_run:
                    self.stop_event.wait(min(.005, max(.001, next_run-now)) if now<next_run else .005); continue
                last=frame.sequence; next_run=now+1/max(1,fps_for_profile(config.max_fps, config.category))
                started=time.perf_counter()
                detections=tuple(backend.predict(frame))
                image=annotate(frame,detections)
                elapsed=(time.perf_counter()-started)*1000
                done=time.monotonic()
                rate=1/(done-prev_done) if prev_done is not None and done>prev_done else 0.
                prev_done=done
                # Never attach predictions to a different source frame.
                # Suppress results from a disconnected/stale source.
                current=self.feed.snapshot()
                if self.stop_event.is_set(): break
                if current[0]!='Live' or current[2] is None or current[4]!=attempt or done-frame.received>2:
                    self._set('Waiting for fresh video / inference too slow',clear=True); continue
                with self.lock:
                    self.result=Result(frame.sequence,attempt,frame.received,image,detections,elapsed,rate,
                                       tuple(getattr(backend,'model_times',())),getattr(backend,'secondary_state',''),frame.data)
                    self.status='Detecting'
                    self.device=backend.description
        except Exception as exc:
            self._set(f'Error: {type(exc).__name__}: {exc}',clear=True)
        finally:
            if self.stop_event.is_set(): self._set('Stopped',clear=True)


def counts(result):
    return Counter(d.label for d in result.detections)
