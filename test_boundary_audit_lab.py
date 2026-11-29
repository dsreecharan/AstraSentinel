import unittest
from PIL import Image
from boundary_audit_lab import Case, fixtures, audit, mean_or_na


class BoundaryAuditTest(unittest.TestCase):
    def setUp(self):
        self.case = Case('test', Image.new('RGB',(100,100)), (0,0,100,100), (20,20,40,40), 'ART')

    def test_counts(self):
        cases = list(fixtures())
        self.assertEqual(len(cases),12)
        self.assertEqual(sum(c.object_box is not None for c in cases),10)
        self.assertEqual(sum(c.text_box is not None for c in cases),8)

    def test_containment(self):
        for c in fixtures():
            if c.object_box:
                x,y,X,Y = c.object_box
                self.assertTrue(0 <= x < X <= c.image.width and 0 <= y < Y <= c.image.height)
                if c.text_box:
                    a,b,A,B = c.text_box
                    self.assertTrue(x <= a < A <= X and y <= b < B <= Y)

    def test_distinct_references(self):
        r = audit(self.case, [(self.case.text_box,'ART')],0)
        self.assertEqual(r['text_iou'],1)
        self.assertAlmostEqual(r['object_iou'],.04)
        self.assertEqual((r['text_hit'],r['exact'],r['boundary_hit']), (1,1,0))

    def test_missing(self):
        r = audit(self.case,[],0)
        self.assertEqual((r['fn'],r['fp'],r['boundary_hit']), (1,0,0))
        self.assertIsNone(r['object_iou'])

    def test_wrong_word(self):
        r = audit(self.case,[(self.case.text_box,'PARK')],0)
        self.assertEqual((r['text_hit'],r['exact']), (1,0))

    def test_duplicate_and_invalid(self):
        r = audit(self.case,[(self.case.text_box,'ART')]*2,1)
        self.assertEqual(r['fp'],2)

    def test_blank(self):
        c = Case('blank',self.case.image,self.case.object_box,None,None)
        r = audit(c,[(self.case.text_box,'ART')],1)
        self.assertEqual((r['fp'],r['fn']), (2,0))
        self.assertIsNone(r['object_iou'])

    def test_mean(self):
        self.assertEqual(mean_or_na([None]),'n/a')
        self.assertEqual(mean_or_na([.5,1,None]),'0.750')


if __name__ == '__main__':
    unittest.main()
