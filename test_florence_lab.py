import unittest
from florence_lab import examples, evaluate_text, MODEL_ID


class FlorenceLabTest(unittest.TestCase):
    def test_fixed_fixtures(self):
        cases=list(examples())
        self.assertEqual(len(cases),4)
        self.assertEqual(sum(c.expected is not None for c in cases),2)
        self.assertTrue(all(c.image.mode=='RGB' for c in cases))

    def test_normalization(self):
        self.assertTrue(evaluate_text(' demo   1234\n','DEMO 1234'))
        self.assertFalse(evaluate_text('DEMO 1235','DEMO 1234'))
        self.assertFalse(evaluate_text(None,'DEMO 1234'))

    def test_model(self):
        self.assertEqual(MODEL_ID,'florence-community/Florence-2-base')


if __name__=='__main__':
    unittest.main()
