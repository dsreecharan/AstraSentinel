"""Start only an owned MediaMTX process; never stop an external server."""
from pathlib import Path
import socket
import os
import subprocess
import threading
from collections import deque
import time
from integrated_feed import CREATE_FLAGS, terminate, write_diagnostic

ROOT = Path(__file__).resolve().parent


def listening():
    # Inspect Windows listener table without initiating RTMP handshakes.
    if os.name == 'nt':
        try:
            output = subprocess.check_output(['netstat', '-ano', '-p', 'tcp'], creationflags=CREATE_FLAGS, timeout=2, text=True, errors='replace')
            for line in output.splitlines():
                fields = line.split()
                if len(fields) >= 5 and fields[0].upper() == 'TCP' and fields[1].endswith(':1935') and fields[2].endswith(':0'):
                    return True
            return False
        except (OSError, subprocess.SubprocessError):
            return False
    try:
        with socket.create_connection(('127.0.0.1', 1935), timeout=.15): return True
    except OSError: return False


def local_ips():
    found = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('1.1.1.1', 80))  # route lookup; no data transmitted
            found.append(s.getsockname()[0])
    except OSError: pass
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError: pass
    return list(dict.fromkeys(ip for ip in found if not ip.startswith(('127.', '169.254.')) and ip != '0.0.0.0'))


class Server:
    def __init__(self):
        self.proc = None
        self.logs = deque(maxlen=200)
        self.lock = threading.Lock()
        self.external = False
        self.error = ''
        self.directory = ROOT / 'MediaMTX'
        existing = Path(r'D:\DJI Proj\MediaMTX')
        if (existing/'mediamtx.exe').is_file() and (existing/'drone.yml').is_file():
            self.directory = existing

    def log(self, msg):
        write_diagnostic('server', str(msg).strip())
        with self.lock: self.logs.append((time.strftime('%H:%M:%S'), str(msg).strip()[:500]))

    def start(self):
        self.error = ''
        if self.proc and self.proc.poll() is None: return
        if listening():
            self.external = True
            self.log('Port 1935 already listening. Using existing service; ownership not assumed.')
            return
        self.external = False
        try:
            self.proc = subprocess.Popen([str(self.directory/'mediamtx.exe'), 'drone.yml'], cwd=str(self.directory),
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                         creationflags=CREATE_FLAGS)
            threading.Thread(target=self._drain, args=(self.proc,), daemon=True).start()
            self.log(f'Started MediaMTX from {self.directory}')
        except OSError as e:
            self.error = str(e); self.log(e)

    def _drain(self, proc):
        with proc.stdout:
            for line in iter(proc.stdout.readline, b''):
                self.log(line.decode('utf-8', 'replace'))
        self.log(f'MediaMTX exited ({proc.wait()}).')

    def status(self, port_open):
        if self.proc and self.proc.poll() is None:
            return 'Owned · listening' if port_open else 'Starting / not listening'
        if port_open: return 'External listener · not owned'
        return 'Stopped' if not self.error else 'Start failed'

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.log('Stopping server owned by this application (requested shutdown).')
            terminate(self.proc)
        self.proc = None

    def get_logs(self):
        with self.lock: return tuple(self.logs)
