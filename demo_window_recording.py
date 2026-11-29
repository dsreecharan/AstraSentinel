"""Window-only MP4 capture for the isolated generated-scene demo console."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

from PIL import Image, ImageGrab, ImageOps
from session_reporting import ReportRecorder

FPS=10
SIZE=(1280,720)


def normalize_window(image):
    return ImageOps.pad(image.convert('RGB'),SIZE,method=Image.Resampling.BILINEAR,color='#101720')


def own_visible_window(hwnd):
    if os.name!='nt':
        return False
    u=ctypes.windll.user32
    u.GetForegroundWindow.restype=wintypes.HWND
    pid=wintypes.DWORD()
    u.GetWindowThreadProcessId(wintypes.HWND(hwnd),ctypes.byref(pid))
    return (pid.value==os.getpid() and bool(u.IsWindowVisible(wintypes.HWND(hwnd)))
            and not u.IsIconic(wintypes.HWND(hwnd))
            and u.GetForegroundWindow()==hwnd)


class DemoWindowRecorder(ReportRecorder):
    def __init__(self,root):
        super().__init__()
        self.root=root
        self.capture_thread=None
        self.capture_error=None
        self.capture_stop=threading.Event()
        self.process=None
        self.partial=None

    def start(self,session,now,folder):
        if os.name!='nt':
            raise RuntimeError('Window recording is supported on Windows only.')
        # Only the synthetic-only console may instantiate this recorder.
        if self.root.title()!='AstraSentinel | SYNTHETIC DEMO ONLY':
            raise RuntimeError('Start the isolated synthetic demo console.')
        if self.active or (self.worker and self.worker.is_alive()):
            raise RuntimeError('Recording or finalization already active.')
        exe=shutil.which('ffmpeg')
        if not exe:
            raise RuntimeError('FFmpeg is required for demo video.')
        u=ctypes.windll.user32
        u.GetAncestor.restype=wintypes.HWND
        hwnd=u.GetAncestor(wintypes.HWND(self.root.winfo_id()),2)
        if not hwnd or not own_visible_window(hwnd):
            raise RuntimeError('Keep the demo window visible and in the foreground.')
        super().start(session,now,folder)
        self.capture_error=None
        self.capture_stop=threading.Event()
        self.partial=Path(folder)/(f'rec{self.recording_index:03d}.partial.mp4')
        self.status='Recording demo window + CSV'
        self.capture_thread=threading.Thread(target=self.capture_window,args=(exe,hwnd),daemon=False)
        self.capture_thread.start()

    def tick(self,session,now):
        if self.active and self.capture_error is not None:
            self.stop(session,now)
            return
        super().tick(session,now)

    def capture_window(self,exe,hwnd):
        proc=None
        frames=0
        try:
            proc=subprocess.Popen([exe,'-hide_banner','-loglevel','error','-n','-f','rawvideo',
                '-pixel_format','rgb24','-video_size','1280x720','-framerate',str(FPS),
                '-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-threads','2',
                '-pix_fmt','yuv420p','-movflags','+faststart',str(self.partial)],
                stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            self.process=proc
            while not self.capture_stop.is_set():
                started=time.monotonic()
                if not own_visible_window(hwnd):
                    raise RuntimeError('Demo window lost foreground or was minimized.')
                im=ImageGrab.grab(window=hwnd)
                if not own_visible_window(hwnd):
                    raise RuntimeError('Demo window changed focus during capture.')
                if self.capture_stop.is_set():
                    break
                proc.stdin.write(normalize_window(im).tobytes())
                frames+=1
                self.capture_stop.wait(max(0,1/FPS-(time.monotonic()-started)))
            proc.stdin.close()
            if proc.wait(timeout=30)!=0 or not frames:
                raise RuntimeError('No complete demo video was encoded.')
        except Exception as exc:
            self.capture_error=str(exc)
        finally:
            if proc is not None:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                if proc.stdin is not None and not proc.stdin.closed:
                    try:
                        proc.stdin.close()
                    except OSError:
                        pass
            self.process=None

    def stop(self,session,now):
        if self.active:
            self.capture_stop.set()
        super().stop(session,now)

    def finish_video(self,path):
        self.capture_stop.set()
        if self.capture_thread:
            self.capture_thread.join(35)
            if self.capture_thread.is_alive():
                proc=self.process
                if proc is not None:
                    proc.kill()
                self.capture_thread.join(5)
            if self.capture_thread.is_alive():
                raise RuntimeError('Window capture worker did not stop; partial file retained.')
        if self.capture_error:
            if self.partial and self.partial.exists():
                self.partial.unlink()
            raise RuntimeError('Demo capture failed: '+self.capture_error)
        if self.partial is None or not self.partial.is_file() or not self.partial.stat().st_size:
            raise RuntimeError('No completed demo MP4.')
        self.partial.replace(path)
        return path.name
