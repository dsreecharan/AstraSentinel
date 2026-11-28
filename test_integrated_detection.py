"""Mock backend tests: run with python -m unittest test_detection."""
import time
import unittest
from integrated_detection import Detector, Detection, Settings, counts, annotate
from integrated_feed import Frame, WIDTH, HEIGHT

class Source:
    def __init__(self):
        self.frame=Frame(1,time.monotonic(),bytes(WIDTH*HEIGHT*3)); self.state='Live'; self.attempt=1
    def snapshot(self): return self.state,'',self.frame,30,self.attempt,1,()

class MockBackend:
    description='Test backend'
    def __init__(self,cfg): self.cfg=cfg; self.calls=0
    def predict(self,frame):
        self.calls+=1
        return (Detection((100,100,220,300),'person',.91),Detection((400,300,620,420),'car',.83))

class DetectionTest(unittest.TestCase):
    def test_latest_frame_and_disconnect(self):
        feed=Source(); backend=MockBackend(Settings()); worker=Detector(feed,lambda _:backend)
        worker.start(Settings()); self.addCleanup(worker.stop)
        def wait_for(fn):
            deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                if fn(): return
                time.sleep(.02)
            self.fail('Timed out')
        wait_for(lambda: worker.snapshot()[2] is not None)
        r=worker.snapshot()[2]; self.assertEqual(r.sequence,1); self.assertEqual(counts(r)['person'],1)
        self.assertNotEqual(r.image.getpixel((100,100)),(0,0,0))
        time.sleep(.15); self.assertEqual(backend.calls,1)
        feed.frame=Frame(5,time.monotonic(),feed.frame.data)
        wait_for(lambda: worker.snapshot()[2] is not None and worker.snapshot()[2].sequence==5)
        feed.state='Retrying'; wait_for(lambda: worker.snapshot()[2] is None)
        worker.stop(); worker.thread.join(2); self.assertFalse(worker.thread.is_alive())
    def test_error_does_not_stop_feed(self):
        feed=Source()
        def fail(_): raise RuntimeError('test error')
        worker=Detector(feed,fail); worker.start(Settings()); worker.thread.join(2)
        self.assertIn('test error',worker.snapshot()[0]); self.assertEqual(feed.state,'Live')

if __name__=='__main__': unittest.main()
