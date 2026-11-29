import unittest
from types import SimpleNamespace
import numpy as np
from mapping2d.semantic import coarse_groups, render, aggregate, current_map, Sample


class SemanticTests(unittest.TestCase):
    def test_only_environment(self):
        ids=np.ones((90,160),dtype=int)
        ids[:,80:]=2
        grid=coarse_groups(ids,np.ones_like(ids,dtype=float),{1:"road",2:"person"})
        self.assertTrue((grid[:,:8]==2).all())
        self.assertTrue((grid[:,8:]==0).all())
        self.assertEqual(render(grid,(3,4)).size,(1280,720))

    def test_low_confidence_unknown(self):
        ids=np.ones((90,160),dtype=int)
        self.assertFalse(coarse_groups(ids,np.zeros_like(ids),{1:"tree"}).any())

    def test_no_identity_counts(self):
        r=SimpleNamespace(detections=[SimpleNamespace(label=x) for x in ("person","car","license_plate")])
        self.assertEqual(aggregate(r),(1,1))

    def test_stale_or_new_stream(self):
        sample=Sample(2,3,10,None)
        frame=SimpleNamespace(sequence=4,received=10.5)
        raw=("Live","",frame,30,2,4,())
        self.assertTrue(current_map(sample,raw,11))
        self.assertFalse(current_map(sample,raw,15))
        self.assertFalse(current_map(sample,(*raw[:4],3,*raw[5:]),11))


if __name__=="__main__":
    unittest.main()
