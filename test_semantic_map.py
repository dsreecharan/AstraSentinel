import unittest
from types import SimpleNamespace
import numpy as np
from mapping2d.semantic import coarse_groups, render, aggregate, current_map, Sample, region_contours, GRID, select_device, MIN_FREE_VRAM, compare_environment


class SemanticTests(unittest.TestCase):
    def test_only_environment(self):
        ids=np.ones((90,160),dtype=int)
        ids[:,80:]=2
        grid=coarse_groups(ids,np.ones_like(ids,dtype=float),{1:"road",2:"person"})
        self.assertTrue((grid[:,:40]==2).all())
        self.assertTrue((grid[:,40:]==0).all())
        self.assertEqual(render(grid,(3,4)).size,(1280,720))

    def test_low_confidence_unknown(self):
        ids=np.ones((90,160),dtype=int)
        self.assertFalse(coarse_groups(ids,np.zeros_like(ids),{1:"tree"}).any())

    def test_contours_and_unknown_holes(self):
        ids=np.zeros((90,160),dtype=int)
        ids[10:80,10:150]=1
        ids[30:60,60:100]=2
        grid=coarse_groups(ids,np.ones_like(ids,dtype=float),{1:"building",2:"car"})
        self.assertEqual(grid[22,40],0)
        self.assertEqual(grid.shape,(45,80))
        self.assertTrue(any(group==1 for group,_ in region_contours(grid)))
        self.assertEqual(render(grid).getpixel((24+40*12+6,100+22*12+6)),(233,236,233))

    def test_indoor_environment(self):
        ids=np.ones((90,160),dtype=int)
        self.assertTrue((coarse_groups(ids,np.ones_like(ids,dtype=float),{1:"floor"})==8).all())

    def test_tiny_region_unknown(self):
        ids=np.zeros((90,160),dtype=int)
        ids[0:2,0:2]=1
        self.assertFalse(coarse_groups(ids,np.ones_like(ids,dtype=float),{1:"tree"}).any())

    def test_no_identity_counts(self):
        r=SimpleNamespace(detections=[SimpleNamespace(label=x) for x in ("person","car","license_plate")])
        self.assertEqual(aggregate(r),(1,1))

    def test_device_selection(self):
        cuda=SimpleNamespace(is_available=lambda: True,
                             mem_get_info=lambda _: (MIN_FREE_VRAM*2,MIN_FREE_VRAM*8))
        torch=SimpleNamespace(cuda=cuda)
        self.assertEqual(select_device(torch)[0],"cuda:0")
        self.assertEqual(select_device(torch,False)[0],"cpu")
        cuda.mem_get_info=lambda _: (MIN_FREE_VRAM-1,MIN_FREE_VRAM*8)
        self.assertEqual(select_device(torch)[0],"cpu")
        cuda.is_available=lambda: False
        self.assertEqual(select_device(torch)[0],"cpu")

    def test_environment_comparison(self):
        grid=np.full((GRID[1],GRID[0]),2,dtype=np.uint8)
        result=SimpleNamespace(detections=[SimpleNamespace(label=x) for x in ("road","tree","person","car")])
        self.assertEqual(compare_environment(grid,result),(1,2))
        self.assertIsNone(compare_environment(grid,None))

    def test_stale_or_new_stream(self):
        sample=Sample(2,3,10,None)
        frame=SimpleNamespace(sequence=4,received=10.5)
        raw=("Live","",frame,30,2,4,())
        self.assertTrue(current_map(sample,raw,11))
        self.assertFalse(current_map(sample,raw,15))
        self.assertFalse(current_map(sample,(*raw[:4],3,*raw[5:]),11))


if __name__=="__main__":
    unittest.main()
