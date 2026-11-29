"""Opt-in experimental masking on the same sampled YOLO frame."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import math
import subprocess
import sys
import threading
import time

from PIL import Image, ImageDraw
from integrated_feed import WIDTH, HEIGHT, CREATE_FLAGS, read_exact

SIZE = (1280, 720)
NBYTES = SIZE[0]*SIZE[1]*3
INTERVAL = 5.0
MAX_AGE = 3.0
ROOT = Path(__file__).resolve().parent
# Exact labels only; do not transmit free-form model output.
LABELS = {
    'tree':'Tree', 'trees':'Tree', 'building':'Building', 'buildings':'Building',
    'house':'Building', 'houses':'Building', 'grass':'Grass', 'field':'Field',
    'road':'Road', 'street':'Road', 'sky':'Sky', 'cloud':'Cloud', 'clouds':'Cloud',
    'water':'Water', 'lake':'Water', 'river':'Water', 'mountain':'Mountain',
    'mountains':'Mountain',
}
ALLOWED = frozenset({'Plate mask'})
MAX_BOXES = 16


def valid_box(box, size=SIZE):
    return (isinstance(box,(list,tuple)) and len(box)==4
            and all(type(v) in (int,float) and math.isfinite(v) for v in box)
            and 0 <= box[0] < box[2] <= size[0]
            and 0 <= box[1] < box[3] <= size[1]
            and box[2]-box[0]>=4 and box[3]-box[1]>=4)


def environmental_boxes(parsed):
    if not isinstance(parsed,dict):
        raise ValueError('Invalid object detection response')
    boxes,labels=parsed.get('bboxes'),parsed.get('labels')
    if not isinstance(boxes,list) or not isinstance(labels,list) or len(boxes)!=len(labels):
        raise ValueError('Invalid object detection arrays')
    out=[]
    for box,label in zip(boxes,labels):
        name=LABELS.get(label.strip().lower()) if isinstance(label,str) else None
        if name and valid_box(box):
            item=(name,tuple(box))
            if item not in out:
                out.append(item)
        if len(out)>=MAX_BOXES:
            break
    return tuple(out)


def plate_masks(parsed, size=SIZE):
    """Return fixed-label candidate masks; never model text or identifiers."""
    if not isinstance(parsed, dict):
        raise ValueError('Invalid plate-mask response')
    boxes = parsed.get('bboxes', [])
    labels = parsed.get('bboxes_labels', parsed.get('labels', []))
    if not isinstance(boxes, list) or not isinstance(labels, list) or len(boxes) != len(labels):
        raise ValueError('Invalid plate-mask arrays')
    out = []
    for box, label in zip(boxes, labels):
        if not isinstance(label, str) or label.strip().lower() not in (
                'vehicle registration plate', 'license plate', 'number plate'):
            continue
        if not valid_box(box, size):
            continue
        item = ('Plate mask', tuple(box))
        if item not in out:
            out.append(item)
        if len(out) >= MAX_BOXES:
            break
    return tuple(out)


def coarse_frame(data):
    if len(data) != WIDTH*HEIGHT*3:
        raise ValueError('Unexpected frame dimensions')
    return Image.frombytes('RGB', (WIDTH,HEIGHT), data).resize(SIZE, Image.Resampling.BOX).tobytes()


def decode_message(line, size=SIZE):
    if not line or len(line) > 4096 or not line.endswith(b'\n'):
        raise ValueError('Invalid worker message')
    value = json.loads(line)
    if not isinstance(value, dict):
        raise ValueError('Invalid worker schema')
    if value == {'ready': True}:
        return None
    if set(value) != {'boxes'}:
        raise ValueError('Unexpected worker message')
    rows=value['boxes']
    if not isinstance(rows,list) or len(rows)>MAX_BOXES:
        raise ValueError('Invalid worker boxes')
    out=[]
    for row in rows:
        if (not isinstance(row,list) or len(row)!=2 or not isinstance(row[0],str)
                or row[0] not in ALLOWED or not valid_box(row[1], size)):
            raise ValueError('Unrecognized worker box')
        out.append((row[0],tuple(row[1])))
    return tuple(out)


@dataclass(frozen=True)
class Context:
    primary: object
    boxes: tuple
    ms: float
    input_size: tuple = SIZE


def visible(result, raw, now):
    status, _, frame, _, attempt, _, _ = raw
    if result is None:
        return False
    p=result.primary
    return (status=='Live' and frame is not None and attempt==p.attempt
            and frame.sequence>=p.sequence and 0<=now-frame.received<=1
            and 0<=now-p.received<=MAX_AGE)


def render_sample(result):
    # Draw on the exact annotated frame that supplied the coarse pixels.
    image=result.primary.image.copy()
    draw=ImageDraw.Draw(image)
    sx,sy=image.width/result.input_size[0],image.height/result.input_size[1]
    for label,box in result.boxes:
        x1,y1,x2,y2=box
        coords=(round(x1*sx),round(y1*sy),min(image.width-1,round(x2*sx)),
                min(image.height-1,round(y2*sy)))
        draw.rectangle(coords,fill='black',outline='#c084fc',width=3)
        text='Candidate mask [Florence]'
        lx,ly=coords[0],max(0,coords[1]-22)
        b=draw.textbbox((lx+3,ly+2),text)
        draw.rectangle((lx,ly,min(image.width-1,b[2]+4),min(image.height-1,b[3]+4)),fill='#c084fc')
        draw.text((lx+3,ly+2),text,fill='#101720')
    return image


class ContextWorker:
    input_size = SIZE

    def worker_command(self, exe):
        return [str(exe), '-u', str(Path(__file__).resolve()), '--worker']

    def request_payload(self, primary):
        return coarse_frame(primary.frame_data)

    def __init__(self, feed, detector):
        self.feed = feed
        self.detector = detector
        self.lock = threading.Lock()
        self.event = threading.Event()
        self.thread = None
        self.proc = None
        self.status = 'Stopped'
        self.result = None
        self.deadline = None

    def start(self):
        with self.lock:
            if self.thread is not None and self.thread.is_alive():
                return False
            self.event = threading.Event()
            self.status, self.result = 'Loading cached Florence-2', None
            self.deadline = time.monotonic()+90
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()
        return True

    def stop(self, reason='Stopped'):
        with self.lock:
            self.event.set()
            self.status, self.result, self.deadline = reason, None, None
            proc = self.proc
        if proc is not None:
            try:
                proc.kill()
            except OSError:
                pass

    def snapshot(self):
        with self.lock:
            expired = self.deadline is not None and time.monotonic() > self.deadline
        if expired:
            self.stop('Error: Florence worker timed out')
        with self.lock:
            return self.status, self.result, bool(self.thread and self.thread.is_alive())

    def run(self):
        proc = None
        try:
            exe = ROOT/'.venv-vlm'/'Scripts'/'python.exe'
            if not exe.is_file():
                raise FileNotFoundError('VLM environment missing')
            env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
            proc = subprocess.Popen(self.worker_command(exe),
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, creationflags=CREATE_FLAGS,
                                    cwd=str(ROOT), env=env)
            with self.lock:
                self.proc = proc
                stopped = self.event.is_set()
            if stopped:
                return
            if decode_message(proc.stdout.readline(4097)) is not None:
                raise ValueError('Expected ready message')
            with self.lock:
                if self.event.is_set():
                    return
                self.status, self.deadline = 'Waiting for fresh video', None
            last_sequence = -1
            while not self.event.is_set():
                status, _, frame, _, attempt, _, _ = self.feed.snapshot()
                now = time.monotonic()
                if status != 'Live' or frame is None or not 0 <= now-frame.received <= 1:
                    with self.lock:
                        if not self.event.is_set():
                            self.status, self.result = 'Waiting for fresh video', None
                    self.event.wait(.2)
                    continue
                ai, _, primary = self.detector.snapshot()
                if (ai!='Detecting' or primary is None or primary.frame_data is None
                        or primary.attempt!=attempt or primary.sequence>frame.sequence
                        or not 0<=now-primary.received<=1):
                    with self.lock:
                        if not self.event.is_set():
                            self.status, self.result = 'Waiting for fresh YOLO frame', None
                    self.event.wait(.2)
                    continue
                if primary.sequence == last_sequence:
                    self.event.wait(.2)
                    continue
                last_sequence = primary.sequence
                with self.lock:
                    if self.event.is_set():
                        break
                    self.deadline = now+15
                    self.status = 'Analyzing sampled frame'
                payload = self.request_payload(primary)
                proc.stdin.write(payload)
                proc.stdin.flush()
                boxes = decode_message(proc.stdout.readline(4097), self.input_size)
                if boxes is None:
                    raise ValueError('Unexpected ready message')
                ms = (time.monotonic()-now)*1000
                with self.lock:
                    if self.event.is_set():
                        break
                    self.result = Context(primary,boxes,ms,self.input_size)
                    self.status, self.deadline = 'Experimental plate masks', None
                self.event.wait(max(0., INTERVAL-(time.monotonic()-now)))
        except (OSError, ValueError, RuntimeError):
            with self.lock:
                if not self.event.is_set():
                    self.status = 'Error: Florence worker unavailable or invalid response'
                    self.result = None
        finally:
            if proc is not None:
                try:
                    proc.kill()
                    proc.wait(timeout=3)
                except (OSError, subprocess.TimeoutExpired):
                    pass
                for pipe in (proc.stdin,proc.stdout):
                    if pipe is not None:
                        pipe.close()
            with self.lock:
                self.proc, self.deadline = None, None


def worker():
    # Stdout is reserved for a tiny allowlisted protocol. No free-form labels leave
    # the process. The input is always a coarse 64x36 RGB scene.
    from contextlib import redirect_stdout
    protocol = sys.stdout
    def emit(value):
        protocol.write(json.dumps(value)+'\n')
        protocol.flush()
    with redirect_stdout(sys.stderr):
        import torch
        from transformers import AutoProcessor, Florence2ForConditionalGeneration
        from florence_lab import MODEL_ID, REVISION
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA unavailable')
        device = torch.device('cuda:0')
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float32
        kw = dict(revision=REVISION,local_files_only=True,trust_remote_code=False)
        processor = AutoProcessor.from_pretrained(MODEL_ID,**kw)
        model = Florence2ForConditionalGeneration.from_pretrained(
            MODEL_ID,use_safetensors=True,dtype=dtype,**kw).to(device).eval()
        emit({'ready':True})
        while True:
            payload = read_exact(sys.stdin.buffer,NBYTES)
            if payload is None:
                return
            image = Image.frombytes('RGB',SIZE,payload)
            task = '<OPEN_VOCABULARY_DETECTION>'
            inputs = processor(text=task+'vehicle registration plate',images=image,return_tensors='pt')
            inputs = {k:v.to(device=device,dtype=dtype) if v.is_floating_point()
                      else v.to(device) for k,v in inputs.items()}
            with torch.inference_mode():
                ids = model.generate(**inputs,max_new_tokens=128,num_beams=1,do_sample=False)
            raw = processor.batch_decode(ids,skip_special_tokens=False)[0]
            parsed = processor.post_process_generation(raw,task=task,image_size=image.size)
            emit({'boxes':plate_masks(parsed.get(task))})


if __name__ == '__main__':
    if sys.argv[1:] != ['--worker']:
        raise SystemExit('Launch from the Flight Monitor Florence controls.')
    worker()
