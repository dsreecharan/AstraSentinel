import io
import shutil
import sys
import time
import unittest
from integrated_feed import Feed, WIDTH, HEIGHT, ffmpeg_command, read_exact

class Partial(io.BytesIO):
    def readinto(self, b): return super().readinto(b[:min(3,len(b))])

class TestFeed(unittest.TestCase):
    def test_partial(self):
        self.assertEqual(read_exact(Partial(b'abcdefgh'),8),b'abcdefgh')
        self.assertIsNone(read_exact(Partial(b'abc'),8))
    def test_command(self):
        c=ffmpeg_command('ffmpeg','rtmp://127.0.0.1:1935/live/drone')
        self.assertLess(c.index('-rtmp_buffer'),c.index('-i'))
        self.assertIn('rgb24',c)
        self.assertNotIn('-sync',c)
        self.assertNotIn('-rtmp_buffer',ffmpeg_command('ffmpeg','url',False))
    @unittest.skipUnless(shutil.which('ffmpeg'),'FFmpeg required')
    def test_real_decoder(self):
        def command(exe,url,low):
            return [exe,'-hide_banner','-loglevel','error','-re','-f','lavfi','-i',f'testsrc=size={WIDTH}x{HEIGHT}:rate=10','-pix_fmt','rgb24','-c:v','rawvideo','-threads:v','1','-f','rawvideo','pipe:1']
        f=Feed(command)
        try:
            self.assertTrue(f.start())
            deadline=time.monotonic()+8
            while time.monotonic()<deadline:
                status,_,frame,_,_,seq,_=f.snapshot()
                if frame and seq>=3: break
                time.sleep(.05)
            self.assertEqual(status,'Live')
            self.assertGreaterEqual(seq,3)
            self.assertEqual(len(frame.data),WIDTH*HEIGHT*3)
            self.assertFalse(f.start())
        finally: f.close()
        self.assertFalse(f.thread.is_alive())
        self.assertIsNone(f.snapshot()[2])
        self.assertIsNone(f.proc)
    @unittest.skipUnless(shutil.which('ffmpeg'),'FFmpeg required')
    def test_retry(self):
        f=Feed(lambda *_:[sys.executable,'-c','raise SystemExit(2)'])
        try:
            f.start(); deadline=time.monotonic()+7
            while time.monotonic()<deadline and f.snapshot()[4]<2: time.sleep(.05)
            self.assertGreaterEqual(f.snapshot()[4],2)
        finally: f.close()
        self.assertFalse(f.thread.is_alive())

if __name__=='__main__': unittest.main()
