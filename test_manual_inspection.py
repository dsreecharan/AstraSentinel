import unittest
from manual_inspection import selection_box,format_comparison


def payload(a,b):
    return {'tesseract':{'text':a,'ms':10},'florence':{'text':b,'ms':20}}


class ManualInspectionTest(unittest.TestCase):
    def test_original_pixels(self):
        self.assertEqual(selection_box((60,40),(110,70),(10,20,200,100),(1000,500)),
                         (250,100,500,250))

    def test_reverse_drag(self):
        self.assertEqual(selection_box((110,70),(60,40),(10,20,200,100),(1000,500)),
                         (250,100,500,250))

    def test_clipping(self):
        self.assertEqual(selection_box((60,40),(500,500),(10,20,200,100),(1000,500)),
                         (250,100,1000,500))

    def test_outside_and_click(self):
        self.assertIsNone(selection_box((0,0),(60,40),(10,20,200,100),(1000,500)))
        self.assertIsNone(selection_box((60,40),(61,41),(10,20,200,100),(1000,500)))

    def test_agreement(self):
        text=format_comparison(payload('demo 1234','DEMO 1234'))
        self.assertIn('not verification',text)
        self.assertNotIn('Reference match',text)

    def test_abstention(self):
        self.assertIn('disagreement',format_comparison(payload('DEMO 1234','TEST')))
        self.assertIn('missing reading',format_comparison(payload(None,'TEST')))

    def test_invalid(self):
        bad=payload('TEST','TEST')
        bad['florence']['ms']=float('nan')
        with self.assertRaises(ValueError):
            format_comparison(bad)
        with self.assertRaises(ValueError):
            format_comparison({})
