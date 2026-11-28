import unittest
from plate_model_lab import fixtures, score, summarize


class ModelLabTest(unittest.TestCase):
    def test_fixture_count(self):
        cases=list(fixtures())
        self.assertEqual(len(cases),7)
        self.assertEqual(sum(c.box is None for c in cases),1)

    def test_bounds(self):
        for c in fixtures():
            if c.box is None: continue
            x,y,r,b=c.box
            self.assertTrue(0<=x<r<=c.image.width)
            self.assertTrue(0<=y<b<=c.image.height)

    def test_positive_and_duplicate(self):
        b=(0,0,20,20)
        self.assertEqual(score(b,[(b,.9),(b,.8)]),(1,1,0,1.))

    def test_miss(self):
        self.assertEqual(score((0,0,20,20),[]),(0,0,1,0.))

    def test_negative(self):
        self.assertEqual(score(None,[((0,0,20,20),.9)]),(0,1,0,0.))

    def test_summary(self):
        self.assertEqual(summarize([(1,1,0,1.),(0,0,1,0.)]),(1,1,1,.5,.5))
        self.assertEqual(summarize([(0,0,0,0.)]),(0,0,0,None,None))


if __name__=='__main__': unittest.main()
