"""Synthetic-only competition console. No RTMP reader or external media input."""
import time
import threading
import tkinter as tk
from collections import deque

from demo_scene import scene
from demo_florence import SyntheticContextWorker
from integrated_feed import Feed, Frame, WIDTH, HEIGHT
from flight_console import Console
from demo_window_recording import DemoWindowRecorder


class SyntheticFeed(Feed):
    def start(self,*args,**kwargs):
        if self.thread and self.thread.is_alive():
            return False
        self.stop_event=threading.Event()
        with self.lock:
            self.attempt+=1
            self.frame=None
            self.arrivals.clear()
            self.status='Connecting'
            self.detail='Generated demonstration scene'
        self.thread=threading.Thread(target=self.generate,daemon=True)
        self.thread.start()
        return True

    def generate(self):
        try:
            while not self.stop_event.is_set():
                started=time.monotonic()
                data=scene(self.seq+1).tobytes()
                with self.lock:
                    if self.stop_event.is_set():
                        break
                    self.seq+=1
                    now=time.monotonic()
                    self.frame=Frame(self.seq,now,data)
                    self.arrivals.append(now)
                    self.status='Live'
                    self.detail='SYNTHETIC DEMO | Generated scene, no aircraft'
                self.stop_event.wait(max(0,1/20-(time.monotonic()-started)))
        finally:
            self.set_status('Idle','Generated demo stopped')

    def log(self,message):
        # Never read or append to normal monitoring diagnostics.
        with self.lock:
            self.logs.append((time.strftime('%H:%M:%S'),str(message)[:200]))


class DemoServer:
    proc=None
    def __init__(self):
        self.logs=deque(maxlen=30)
    def status(self,*args):
        return 'Synthetic only'
    def start(self):
        pass
    def stop(self):
        pass
    def log(self,message):
        self.logs.append((time.strftime('%H:%M:%S'),str(message)[:200]))
    def get_logs(self):
        return tuple(self.logs)


class DemoConsole(Console):
    record_label='Record Application (Demo)'
    context_worker_factory=SyntheticContextWorker

    def __init__(self,root):
        super().__init__(root,feed=SyntheticFeed(),server=DemoServer())
        root.title('AstraSentinel | SYNTHETIC DEMO ONLY')

    def recorder_factory(self):
        return DemoWindowRecorder(self.root)

    def refresh_ips(self):
        self.ip.set('')
        self.ipbox['values']=()
        self.ipbox.configure(state='disabled')

    def url_changed(self,*_):
        self.publish.set('')

    def copy_url(self):
        pass

    def copy_logs(self):
        self.root.clipboard_clear()
        self.root.clipboard_append('\n'.join(f'{t} {m}' for t,m in self.server.get_logs()))

    def check_listener(self):
        self.port=False
        self.check_busy=False

    def connect(self):
        self.feed.start()

    def fullscreen(self,event=None):
        if self.recorder.active or (self.recorder.worker and self.recorder.worker.is_alive()):
            return 'break'
        return super().fullscreen(event)

    def toggle_recording(self):
        if not self.recorder.active and self.full_window is not None:
            return
        return super().toggle_recording()


if __name__=='__main__':
    root=tk.Tk()
    DemoConsole(root)
    root.mainloop()
