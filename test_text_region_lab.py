import unittest
from text_region_lab import fixtures, regions, iou, score


class TextRegionLabTest(unittest.TestCase):
    def test_fixtures(self):
        cases = list(fixtures())
        self.assertEqual(len(cases), 7)
        self.assertIsNone(cases[-1].box)
        for case in cases[:-1]:
            x1, y1, x2, y2 = case.box
            self.assertTrue(0 <= x1 < x2 <= case.image.width)
            self.assertTrue(0 <= y1 < y2 <= case.image.height)

    def test_regions(self):
        valid, rejected = regions({'quad_boxes': [[-2, 0, 20, 0, 20, 10, -2, 10]],
                                   'labels': ['TEST']}, (100, 100))
        self.assertEqual(valid, [((0, 0, 20, 10), 'TEST')])
        self.assertEqual(rejected, 0)

    def test_invalid(self):
        valid, rejected = regions({'quad_boxes': [[0]*8, [float('nan')]*8, [1]],
                                   'labels': ['A', 'B', 'C']}, (100, 100))
        self.assertEqual((valid, rejected), ([], 3))

    def test_schema(self):
        with self.assertRaises(ValueError):
            regions({'quad_boxes': [], 'labels': ['A']}, (100, 100))

    def test_iou(self):
        self.assertEqual(iou((0, 0, 10, 10), (0, 0, 10, 10)), 1)
        self.assertEqual(iou((0, 0, 10, 10), (10, 10, 20, 20)), 0)

    def test_score(self):
        box = (0, 0, 10, 10)
        self.assertEqual(score(box, 'TEST', [(box, ' test ')]), (1, 0, 0, 1, 1))
        self.assertEqual(score(box, 'TEST', [(box, 'OTHER')]), (1, 0, 0, 1, 0))
        self.assertEqual(score(box, 'TEST', [(box, 'TEST'), (box, 'TEST')]), (1, 1, 0, 1, 1))

    def test_negative_and_miss(self):
        self.assertEqual(score(None, None, [((0, 0, 1, 1), 'A')], 1), (0, 2, 0, 0, 0))
        self.assertEqual(score((0, 0, 10, 10), 'TEST', []), (0, 0, 1, 0, 0))


if __name__ == '__main__':
    unittest.main()
