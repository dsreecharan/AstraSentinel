import unittest
from recognition_lab import Reading, edit_distance, normalized, metrics, outcome


class RecognitionLabTest(unittest.TestCase):
    def test_normalized(self):
        self.assertEqual(normalized(' demo  1234 '),'DEMO 1234')
        self.assertEqual(normalized(None),'')

    def test_edits(self):
        self.assertEqual(edit_distance('ABC','AXC'),1)
        self.assertEqual(edit_distance('ABC',''),3)
        self.assertEqual(edit_distance('ABC','ABCD'),1)

    def test_metrics(self):
        m=metrics([Reading('ABC',10),Reading('AXC',20),Reading(None,30)],'ABC')
        self.assertEqual((m['total'],m['exact'],m['returned'],m['median_ms']),(3,1,2,20))
        self.assertAlmostEqual(m['cer'],4/9)

    def test_empty(self):
        self.assertIsNone(metrics([])['cer'])
        with self.assertRaises(ValueError): metrics([],'')

    def test_disagreement(self):
        self.assertIn('disagreement',outcome(Reading('A',1),Reading('B',2)))
        self.assertIn('missing',outcome(Reading(None,1),Reading('B',2)))

    def test_agreement_not_verification(self):
        self.assertEqual(outcome(Reading(' abc ',1),Reading('ABC',2)),'agreement (not verification)')


if __name__=='__main__':
    unittest.main()
