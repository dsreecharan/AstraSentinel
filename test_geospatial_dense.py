import unittest
from pathlib import Path

from geospatial.dense import commands


class DenseTests(unittest.TestCase):
    def test_pipeline(self):
        stages = commands("colmap", Path("session"), Path("model"),
                          Path("dense"), 960, 4, 10, 10)
        self.assertEqual([s[1][1] for s in stages],
                         ["image_undistorter", "patch_match_stereo", "stereo_fusion", "poisson_mesher"])
        stereo = stages[1][1]
        self.assertEqual(stereo[stereo.index("--PatchMatchStereo.geom_consistency") + 1], "1")
        fusion = stages[2][1]
        self.assertEqual(fusion[fusion.index("--input_type") + 1], "geometric")
        self.assertEqual(stages[-1][1][stages[-1][1].index("--input_path") + 1], Path("dense/fused.ply"))

    def test_optional_texture(self):
        stages = commands("colmap", Path("session"), Path("model"),
                          Path("dense"), 960, 4, 10, 10, True)
        self.assertEqual(stages[-1][1][1], "mesh_texturer")


if __name__ == "__main__":
    unittest.main()
