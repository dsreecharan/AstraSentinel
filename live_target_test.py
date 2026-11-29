"""Live optical calibration of one fixed fictional fiducial, not an ANPR system."""
from dataclasses import dataclass
import threading
import time
from PIL import ImageDraw

MARKER_ID=17
INTERVAL=.5


def detector():
    import cv2
    if not hasattr(cv2,'aruco') or not hasattr(cv2.aruco,'ArucoDetector'):
        raise RuntimeError('OpenCV ArUco API is unavailable in the existing environment.')
    dictionary=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    return cv2.aruco.ArucoDetector(dictionary,cv2.aruco.DetectorParameters())


def find_target(rgb, backend):
    import cv2
    corners,ids,_=backend.detectMarkers(cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY))
    if ids is None:
        return None
    matches=[c for c,i in zip(corners,ids.flatten()) if int(i)==MARKER_ID]
    # A single known marker only; never expose other marker identities.
    if len(matches)!=1:
        return None
    return tuple((float(x),float(y)) for x,y in matches[0].reshape(4,2))


@dataclass(frozen=True)
class Sample:
    primary: object
    image: object
    found: bool
    ms: float


def target_current(sample,raw,now):
    if sample is None or raw[0]!='Live' or raw[2] is None:
        return False
    p=sample.primary
    return (raw[4]==p.attempt and raw[2].sequence>=p.sequence
            and 0<=now-raw[2].received<=1 and 0<=now-p.received<=1)


class TargetWorker:
    def __init__(self,feed,primary):
        self.feed=feed
        self.primary=primary
        self.lock=threading.Lock()
        self.event=threading.Event()
        self.thread=None
        self.status='Off'
        self.sample=None

    def snapshot(self):
        with self.lock:
            return self.status,self.sample

    def start(self):
        with self.lock:
            if self.thread is not None and self.thread.is_alive():
                return False
            self.event=threading.Event()
            self.status='Waiting for fresh YOLO frame'
            self.sample=None
            self.thread=threading.Thread(target=self.run,daemon=True)
            self.thread.start()
            return True

    def stop(self):
        with self.lock:
            self.event.set()
            self.status='Off'
            self.sample=None

    def run(self):
        try:
            import numpy as np
            backend=detector()
            last=None
            while not self.event.is_set():
                raw=self.feed.snapshot()
                state,_,p=self.primary.snapshot()
                now=time.monotonic()
                if (state!='Detecting' or p is None or p.frame_data is None
                    or raw[0]!='Live' or raw[2] is None or raw[4]!=p.attempt
                    or raw[2].sequence<p.sequence or not 0<=now-raw[2].received<=1
                    or not 0<=now-p.received<=1):
                    with self.lock:
                        if not self.event.is_set():
                            self.status='Waiting for fresh YOLO frame'
                            self.sample=None
                    self.event.wait(.1)
                    continue
                key=(p.attempt,p.sequence)
                if key==last:
                    self.event.wait(.1)
                    continue
                last=key
                start=time.perf_counter()
                rgb=np.frombuffer(p.frame_data,dtype=np.uint8).reshape(p.image.height,p.image.width,3)
                points=find_target(rgb,backend)
                image=p.image.copy()
                if points is not None:
                    draw=ImageDraw.Draw(image)
                    draw.line((*points,points[0]),fill='#59d7b0',width=4)
                    draw.text((12,12),'FICTIONAL TEST TARGET',fill='#59d7b0')
                sample=Sample(p,image,points is not None,(time.perf_counter()-start)*1000)
                with self.lock:
                    if self.event.is_set():
                        break
                    self.status='Optical test | CPU'
                    self.sample=sample
                self.event.wait(INTERVAL)
        except Exception as exc:
            with self.lock:
                if not self.event.is_set():
                    self.status='Target test unavailable: '+str(exc)[:120]
                    self.sample=None


def make_fixture(path):
    import cv2
    from PIL import Image, ImageDraw
    dictionary=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    marker=cv2.aruco.generateImageMarker(dictionary,MARKER_ID,400)
    im=Image.new('RGB',(720,620),'white')
    im.paste(Image.fromarray(marker).convert('RGB'),(160,70))
    draw=ImageDraw.Draw(im)
    draw.text((160,505),'FICTIONAL CAMERA CALIBRATION TARGET',fill='black')
    draw.text((160,535),'NOT A VEHICLE REGISTRATION',fill='black')
    im.save(path)


if __name__=='__main__':
    make_fixture('fictional_camera_target.png')
