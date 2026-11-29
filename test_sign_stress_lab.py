import unittest
from sign_stress_lab import fixtures, score, normalized


class SignStressLabTest(unittest.TestCase):
    def test_counts(self):
        cases = list(fixtures())
        self.assertEqual(len(cases), 24)
        self.assertEqual(sum(bool(c.targets) for c in cases), 16)
        self.assertEqual(sum(len(c.targets) for c in cases), 22)

    def test_bounds(self):
        for c in fixtures():
            for (x1, y1, x2, y2), word in c.targets:
                self.assertTrue(0 <= x1 < x2 <= c.image.width)
                self.assertTrue(0 <= y1 < y2 <= c.image.height)
                self.assertTrue(word.isalpha())

    def test_deterministic(self):
        a, b = list(fixtures()), list(fixtures())
        self.assertEqual([(c.name, c.targets) for c in a], [(c.name, c.targets) for c in b])
        self.assertEqual(a[11].image.tobytes(), b[11].image.tobytes())

    def test_normalization(self):
        self.assertEqual(normalized('  lab  '), 'LAB')

    def test_duplicate(self):
        box = (0, 0, 20, 10)
        self.assertEqual(score([(box, 'LAB')], [(box, 'LAB'), (box, 'LAB')])[:4], (1, 1, 0, 1))

    def test_negative(self):
        self.assertEqual(score([], [((0, 0, 20, 10), 'TEST')], 1)[:4], (0, 2, 0, 0))

    def test_wrong_text(self):
        box = (0, 0, 20, 10)
        self.assertEqual(score([(box, 'LAB')], [(box, 'TEST')])[:4], (1, 0, 0, 0))

    def test_maximum_matching(self):
        a = (0, 0, 10, 10)
        b = (4, 0, 14, 10)
        shared = (2, 0, 12, 10)
        unique = (0, 0, 6, 10)
        self.assertEqual(score([(a, 'LAB'), (b, 'TEST')],
                               [(shared, 'TEST'), (unique, 'LAB')])[:4], (2, 0, 0, 2))


if __name__ == '__main__':
    unittest.main()
