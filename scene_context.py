"""Opt-in, coarse environmental context. No OCR, identity, tracking or exports."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

from PIL import Image
from integrated_feed import WIDTH, HEIGHT, CREATE_FLAGS, read_exact

SIZE = (64, 36)
NBYTES = SIZE[0]*SIZE[1]*3
INTERVAL = 2.0
MAX_AGE = 5.0
ROOT = Path(__file__).resolve().parent
CATEGORIES = {
    'Sky': ('sky', 'cloud', 'clouds'),
    'Vegetation': ('tree', 'trees', 'grass', 'vegetation', 'forest', 'plants'),
    'Built structures': ('building', 'buildings', 'house', 'houses', 'architecture'),
    'Road-like surface': ('road', 'street', 'pavement', 'highway'),
    'Water': ('water', 'river', 'lake', 'sea', 'ocean'),
    'Indoor-like setting': ('room', 'indoors', 'interior'),
}


def scene_categories(caption):
    # A restricted vocabulary of unverified model suggestions, not a classifier.
    words = set(re.findall(r'[a-z]+', caption.lower())) if isinstance(caption, str) else set()
    return tuple(name for name, terms in CATEGORIES.items() if words.intersection(terms))


def coarse_frame(data):
    if len(data) != WIDTH*HEIGHT*3:
        raise ValueError('Unexpected frame dimensions')
    return Image.frombytes('RGB', (WIDTH,HEIGHT), data).resize(SIZE, Image.Resampling.BOX).tobytes()


def decode_message(line):
    if not line or len(line) > 4096 or not line.endswith(b'\n'):
        raise ValueError('Invalid worker message')
    value = json.loads(line)
    if not isinstance(value, dict):
        raise ValueError('Invalid worker schema')
    if value == {'ready': True}:
        return None
    if set(value) != {'categories'}:
        raise ValueError('Unexpected worker message')
    cats = value['categories']
    if (not isinstance(cats,list) or len(cats)>len(CATEGORIES)
            or any(not isinstance(c,str) or c not in CATEGORIES for c in cats)
            or len(set(cats)) != len(cats)):
        raise ValueError('Unrecognized worker categories')
    return tuple(cats)


@dataclass(frozen=True)
class Context:
    attempt: int
    sequence: int
    received: float
    categories: tuple
    ms: float


def visible(result, raw, now):
    status, _, frame, _, attempt, _, _ = raw
    return (result is not None and status == 'Live' and frame is not None
            and attempt == result.attempt and frame.sequence >= result.sequence
            and 0 <= now-frame.received <= 1
            and 0 <= now-result.received <= MAX_AGE)


class ContextWorker:
    def __init__(self, feed):
        self.feed = feed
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
            self.stop('Error: context worker timed out')
        with self.lock:
            return self.status, self.result, bool(self.thread and self.thread.is_alive())

    def run(self):
        proc = None
        try:
            exe = ROOT/'.venv-vlm'/'Scripts'/'python.exe'
            if not exe.is_file():
                raise FileNotFoundError('VLM environment missing')
            env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
            proc = subprocess.Popen([str(exe), '-u', str(Path(__file__).resolve()), '--worker'],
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
                if frame.sequence == last_sequence:
                    self.event.wait(.2)
                    continue
                last_sequence = frame.sequence
                with self.lock:
                    if self.event.is_set():
                        break
                    self.deadline = now+15
                    self.status = 'Analyzing coarse scene'
                payload = coarse_frame(frame.data)
                proc.stdin.write(payload)
                proc.stdin.flush()
                cats = decode_message(proc.stdout.readline(4097))
                if cats is None:
                    raise ValueError('Unexpected ready message')
                ms = (time.monotonic()-now)*1000
                with self.lock:
                    if self.event.is_set():
                        break
                    self.result = Context(attempt,frame.sequence,frame.received,cats,ms)
                    self.status, self.deadline = 'Experimental suggestions', None
                self.event.wait(max(0., INTERVAL-(time.monotonic()-now)))
        except (OSError, ValueError, RuntimeError):
            with self.lock:
                if not self.event.is_set():
                    self.status = 'Error: context worker unavailable or invalid response'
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
    # Stdout is reserved for a tiny allowlisted protocol. No raw captions leave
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
            task = '<CAPTION>'
            inputs = processor(text=task,images=image,return_tensors='pt')
            inputs = {k:v.to(device=device,dtype=dtype) if v.is_floating_point()
                      else v.to(device) for k,v in inputs.items()}
            with torch.inference_mode():
                ids = model.generate(**inputs,max_new_tokens=48,num_beams=1,do_sample=False)
            raw = processor.batch_decode(ids,skip_special_tokens=False)[0]
            parsed = processor.post_process_generation(raw,task=task,image_size=image.size)
            emit({'categories':scene_categories(parsed.get(task))})


if __name__ == '__main__':
    if sys.argv[1:] != ['--worker']:
        raise SystemExit('Launch from the Flight Monitor scene context panel.')
    worker()
