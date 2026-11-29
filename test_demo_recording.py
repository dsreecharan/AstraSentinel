import tempfile
import unittest
from pathlib import Path
from PIL import Image
from demo_console import scene, SyntheticFeed
from demo_window_recording import normalize_window
from session_counter import SessionCounter
from session_reporting import ReportRecorder


class DemoRecordingTest(unittest.TestCase):
    def test_scene(self):
        self.assertEqual(scene(1).size,(1280,720))
        self.assertNotEqual(scene(1).tobytes(),scene(2).tobytes())

    def test_window_size(self):
        self.assertEqual(normalize_window(Image.new('RGB',(900,700))).size,(1280,720))

    def test_normal_recording_csv_only(self):
        s=SessionCounter()
        s.update(10,True,1,None,'People only')
        with tempfile.TemporaryDirectory() as folder:
            r=ReportRecorder()
            r.start(s,10,folder)
            r.tick(s,11)
            r.stop(s,12)
            r.worker.join(5)
            self.assertFalse(r.worker.is_alive())
            self.assertTrue((Path(folder)/'rec001_timeline.csv').is_file())
            self.assertFalse((Path(folder)/'rec001.mp4').exists())
            self.assertIsNone(r.metadata['recording_report_file'])

    def test_synthetic_source(self):
        f=SyntheticFeed()
        self.assertTrue(f.start('ignored'))
        try:
            import time
            deadline=time.monotonic()+3
            while f.snapshot()[2] is None and time.monotonic()<deadline:
                time.sleep(.02)
            self.assertIsNotNone(f.snapshot()[2])
            self.assertIsNone(f.proc)
        finally:
            f.close()
