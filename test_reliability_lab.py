import unittest
from reliability_lab import trials, signature, record, summarize, ratio


class ReliabilityLabTest(unittest.TestCase):
    def test_counts(self):
        cases = list(trials())
        self.assertEqual(len(cases), 32)
        self.assertEqual(sum(len(c.targets) for c in cases), 26)
        self.assertEqual(sum(not c.targets for c in cases), 12)

    def test_pairs(self):
        cases = list(trials())[-8:]
        for a, b in zip(cases[::2], cases[1::2]):
            self.assertEqual(a.group, 'paired_positive')
            self.assertEqual(b.group, 'paired_negative')
            self.assertEqual(a.image.size, b.image.size)
            self.assertNotEqual(a.image.tobytes(), b.image.tobytes())
            self.assertEqual(len(a.targets), 1)
            self.assertFalse(b.targets)

    def test_empty_negative(self):
        row = record([], [], 0)
        self.assertTrue(row['empty'])
        self.assertEqual(row['fp'], 0)

    def test_malformed_negative(self):
        row = record([], [], 1)
        self.assertFalse(row['empty'])
        self.assertEqual((row['fp'], row['invalid']), (1, 1))

    def test_valid_negative(self):
        row = record([], [((0,0,10,10), 'LAB')], 0)
        self.assertEqual((row['fp'], row['valid']), (1, 1))

    def test_missed_positive(self):
        row = record([((0,0,10,10), 'LAB')], [], 0)
        self.assertEqual(row['fn'], 1)
        self.assertTrue(row['empty'])

    def test_signature(self):
        a = [((0,0,10,10), 'LAB')]
        self.assertEqual(signature(a, 0), signature(a, 0))
        self.assertNotEqual(signature(a, 0), signature(a, 1))
        self.assertNotEqual(signature(a, 0), signature([((0,0,10,10), 'TEST')],0))

    def test_summary(self):
        s = summarize([record([], [], 0), record([], [], 1)])
        self.assertEqual((s['empty'], s['any_output'], s['fp']), (1,1,1))
        self.assertEqual(ratio(0,0), 'n/a')


if __name__ == '__main__':
    unittest.main()
