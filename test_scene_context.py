import unittest
from types import SimpleNamespace
from scene_context import (Context, ContextWorker, SIZE, NBYTES, WIDTH, HEIGHT,
                           coarse_frame, decode_message, scene_categories, visible)


class SceneContextTest(unittest.TestCase):
    def test_categories(self):
        self.assertEqual(scene_categories('Trees beside a road under the sky.'),
                         ('Sky','Vegetation','Road-like surface'))

    def test_no_free_text(self):
        self.assertEqual(scene_categories('DEMO 1234, a person and a red car'),())
        self.assertEqual(scene_categories(None),())

    def test_coarse(self):
        data = bytes([20,40,60])*(WIDTH*HEIGHT)
        self.assertEqual(coarse_frame(data),bytes([20,40,60])*(SIZE[0]*SIZE[1]))
        self.assertEqual(len(coarse_frame(data)),NBYTES)

    def test_bad_frame(self):
        with self.assertRaises(ValueError):
            coarse_frame(b'x')

    def test_protocol(self):
        self.assertIsNone(decode_message(b'{"ready":true}\n'))
        self.assertEqual(decode_message(b'{"categories":["Sky"]}\n'),('Sky',))

    def test_bad_protocol(self):
        for line in (b'',b'{"categories":["arbitrary"]}\n',b'{"categories":["Sky","Sky"]}\n',
                     b'{"categories":[],"caption":"text"}\n',b'{"categories":[]}',
                     b'{"categories":1}\n'):
            with self.subTest(line=line),self.assertRaises(ValueError):
                decode_message(line)

    def test_visibility(self):
        r = Context(1,10,10.,('Sky',),100.)
        frame = SimpleNamespace(sequence=11,received=12.)
        raw = ('Live','',frame,0,1,11,())
        self.assertTrue(visible(r,raw,12.))
        self.assertFalse(visible(r,raw,16.))
        self.assertFalse(visible(r,('Live','',frame,0,2,11,()),12.))
        self.assertFalse(visible(r,('Retrying','',frame,0,1,11,()),12.))
        self.assertFalse(visible(r,('Live','',SimpleNamespace(sequence=9,received=12.),0,1,9,()),12.))

    def test_idle_stop(self):
        w = ContextWorker(None)
        w.stop()
        self.assertEqual(w.snapshot(),('Stopped',None,False))


if __name__ == '__main__':
    unittest.main()
