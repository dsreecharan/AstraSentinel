"""Bounded latest-frame FFmpeg reader, independent of the desktop UI."""
import os
import shutil
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

DIAGNOSTIC_FILE = Path(__file__).resolve().parent / "flight_monitor_diagnostics.log"
LOG_LOCK = threading.Lock()

def write_diagnostic(source, message):
    try:
        with LOG_LOCK, DIAGNOSTIC_FILE.open("a", encoding="utf-8") as out:
            out.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{source}] {message}\n")
    except OSError:
        pass

WIDTH, HEIGHT = 1280, 720
URL = 'rtmp://127.0.0.1:1935/live/drone'
CREATE_FLAGS = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

@dataclass(frozen=True)
class Frame:
    sequence: int
    received: float
    data: bytes


def ffmpeg_command(exe, url, low_latency=True):
    opts = ['-fflags', 'nobuffer', '-flags', 'low_delay', '-rtmp_buffer', '100'] if low_latency else []
    return [exe, '-hide_banner', '-nostdin', '-loglevel', 'info', '-nostats', *opts,
            '-rw_timeout', '5000000', '-i', url, '-map', '0:v:0', '-an', '-sn', '-dn',
            '-vf', f'scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2',
            '-pix_fmt', 'rgb24', '-c:v', 'rawvideo', '-threads:v', '1', '-fps_mode', 'passthrough', '-f', 'rawvideo', 'pipe:1']


def read_exact(pipe, n):
    data = bytearray(n)
    view = memoryview(data)
    pos = 0
    while pos < n:
        count = pipe.readinto(view[pos:])
        if not count:
            return None
        pos += count
    return bytes(data)


def terminate(proc):
    if proc and proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2)
        except OSError:
            pass


class Feed:
    def __init__(self, command_factory=ffmpeg_command):
        self.command_factory = command_factory
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread = None
        self.proc = None
        self.frame = None
        self.seq = 0
        self.arrivals = deque(maxlen=180)
        self.logs = deque(maxlen=300)
        self.status = 'Idle'
        self.attempt = 0
        self.detail = 'Start the server, then publish from DJI GO 4.'

    def log(self, message):
        message = str(message).strip()
        write_diagnostic('decoder', message)
        with self.lock:
            self.logs.append((time.strftime('%H:%M:%S'), message[:800]))

    def set_status(self, status, detail):
        with self.lock:
            self.status, self.detail = status, detail

    def start(self, url=URL, low_latency=True):
        if self.thread and self.thread.is_alive():
            return False
        exe = shutil.which('ffmpeg')
        if not exe:
            self.set_status('Error', 'FFmpeg not found on PATH. Install FFmpeg and reopen the app.')
            return False
        self.stop_event = threading.Event()
        with self.lock:
            self.frame = None
            self.arrivals.clear()
            self.attempt = 0
            self.status, self.detail = 'Connecting', 'Opening RTMP reader…'
        self.thread = threading.Thread(target=self._supervise, args=(exe, url, low_latency), daemon=True)
        self.thread.start()
        return True

    def stop(self):
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.set_status('Stopping', 'Closing decoder…')
        else:
            self.set_status('Idle', 'Reader stopped.')
        with self.lock:
            self.frame = None
            self.arrivals.clear()

    def close(self):
        self.stop()
        if self.thread:
            self.thread.join(5)

    def snapshot(self):
        now = time.monotonic()
        with self.lock:
            recent = [t for t in self.arrivals if now-t <= 2]
            fps = (len(recent)-1)/(recent[-1]-recent[0]) if len(recent)>1 and recent[-1]>recent[0] else 0
            return self.status, self.detail, self.frame, fps, self.attempt, self.seq, tuple(self.logs)

    def _supervise(self, exe, url, low_latency):
        use_low_latency = low_latency
        while not self.stop_event.is_set():
            with self.lock:
                self.attempt += 1
                self.frame = None
                self.arrivals.clear()
            self.set_status('Connecting', 'Waiting for a decodable video frame…')
            proc = None
            pumps = []
            received_frame = False
            self.log('Opening ' + ('low-latency' if use_low_latency else 'compatibility') + ' decoder.')
            try:
                command = self.command_factory(exe, url, use_low_latency)
                self.log(subprocess.list2cmdline(command))
                proc = subprocess.Popen(command, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, bufsize=0,
                                        creationflags=CREATE_FLAGS)
                self.proc = proc
                self.log('FFmpeg reader started.')
                for target in (self._frames, self._stderr):
                    t = threading.Thread(target=target, args=(proc,), daemon=True)
                    t.start(); pumps.append(t)
                started = time.monotonic()
                while not self.stop_event.wait(0.2) and proc.poll() is None:
                    with self.lock:
                        last = self.frame.received if self.frame else None
                    if (last is None and time.monotonic()-started > 20) or (last is not None and time.monotonic()-last > 5):
                        self.log('No fresh frames: restarting decoder.')
                        break
                if not self.stop_event.is_set():
                    self.set_status('Retrying', 'Stream ended or stalled. Reconnecting automatically…')
            except OSError as e:
                self.log(e)
                self.set_status('Retrying', str(e))
            finally:
                with self.lock:
                    received_frame = self.frame is not None
                if proc and proc.poll() is not None:
                    self.log(f'FFmpeg exited with code {proc.returncode}.')
                terminate(proc)
                for t in pumps: t.join(2)
                if proc:
                    for pipe in (proc.stdout, proc.stderr):
                        if pipe: pipe.close()
                self.proc = None
            with self.lock:
                self.frame = None
                self.arrivals.clear()
            if use_low_latency and not received_frame and not self.stop_event.is_set():
                use_low_latency = False
                self.log('No frame received in low-latency mode; retrying with compatibility settings.')
            if self.stop_event.wait(2): break
        self.set_status('Idle', 'Reader stopped.')

    def _frames(self, proc):
        try:
            while not self.stop_event.is_set():
                data = read_exact(proc.stdout, WIDTH*HEIGHT*3)
                if data is None: break
                now = time.monotonic()
                with self.lock:
                    if self.stop_event.is_set(): break
                    self.seq += 1
                    self.frame = Frame(self.seq, now, data)
                    self.arrivals.append(now)
                    self.status, self.detail = 'Live', 'Receiving decoded video frames.'
        except (OSError, ValueError) as e:
            self.log(f'Frame reader: {e}')

    def _stderr(self, proc):
        try:
            for line in iter(proc.stderr.readline, b''):
                self.log(line.decode('utf-8', 'replace'))
        except (OSError, ValueError):
            pass
