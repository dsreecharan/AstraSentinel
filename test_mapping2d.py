import unittest
import cv2
import numpy as np
from mapping2d.mosaic import build


class MosaicTests(unittest.TestCase):
    def test_translated_static_texture(self):
        rng = np.random.default_rng(42)
        scene = rng.integers(0, 256, (480, 800, 3), dtype=np.uint8)
        samples = [(float(i), scene[:, x:x+480].copy())
                   for i, x in enumerate((0, 80, 160))]
        canvas, quality = build(samples)
        self.assertEqual(sum(q["status"] == "accepted" for q in quality), 3)
        self.assertGreater(canvas.shape[1], 600)
        self.assertEqual(canvas.shape[2], 4)

    def test_blank_rejected(self):
        blank = np.zeros((480, 480, 3), np.uint8)
        with self.assertRaises(ValueError):
            build([(0, blank), (1, blank), (2, blank)])


if __name__ == "__main__":
    unittest.main()
