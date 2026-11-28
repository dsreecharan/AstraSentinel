import math
import unittest
from spatial_lab import Camera,footprint,polygon_area,SimulatedPoseSample,nearest_simulated_pose


class SpatialLabTest(unittest.TestCase):
    def test_vertical_fov(self):
        self.assertAlmostEqual(Camera(hfov=90,aspect=1).vfov,90)

    def test_nadir_square(self):
        p=footprint(Camera(height=10,hfov=90,aspect=1))
        self.assertAlmostEqual(polygon_area(p),400)

    def test_height_scaling(self):
        self.assertAlmostEqual(polygon_area(footprint(Camera(height=40))),
                               4*polygon_area(footprint(Camera(height=20))))

    def test_heading_rotation(self):
        a=footprint(Camera(heading=0))
        b=footprint(Camera(heading=90))
        for (e,n),(e2,n2) in zip(a,b):
            self.assertAlmostEqual(e2,n)
            self.assertAlmostEqual(n2,-e)

    def test_horizon_rejection(self):
        self.assertIsNone(footprint(Camera(depression=0)))
        self.assertIsNone(polygon_area(None))

    def test_oblique_area(self):
        self.assertGreater(polygon_area(footprint(Camera(depression=60))),
                           polygon_area(footprint(Camera())))

    def test_invalid(self):
        for kwargs in ({'height':0},{'hfov':180},{'heading':math.nan},{'aspect':0}):
            with self.assertRaises(ValueError):
                Camera(**kwargs)

    def test_timing_match(self):
        a=SimulatedPoseSample(.1,Camera())
        b=SimulatedPoseSample(.2,Camera())
        self.assertEqual(nearest_simulated_pose(.14,[a,b]),a)

    def test_timing_reject(self):
        self.assertIsNone(nearest_simulated_pose(1,[SimulatedPoseSample(.1,Camera())]))
        self.assertIsNone(nearest_simulated_pose(1,[]))

    def test_timing_boundary(self):
        a=SimulatedPoseSample(.1,Camera())
        self.assertEqual(nearest_simulated_pose(.2,[a],.1),a)
        with self.assertRaises(ValueError):
            nearest_simulated_pose(.2,[a],-1)
