import unittest
from manual_inspection import format_florence


class FlorenceOnlyTest(unittest.TestCase):
    def test_unverified(self):
        result=format_florence({'text':'DEMO 1234','ms':25})
        self.assertIn('DEMO 1234',result)
        self.assertIn('Unverified single-engine',result)
        self.assertIn('Manual review required',result)

    def test_missing(self):
        for text in (None,'','   '):
            self.assertIn('No reading',format_florence({'text':text,'ms':25}))

    def test_invalid(self):
        for value in ({},{'text':'TEST','ms':float('nan')},
                      {'text':'TEST','ms':-1},{'text':42,'ms':20}):
            with self.assertRaises(ValueError):
                format_florence(value)
