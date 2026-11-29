import tempfile
import unittest
from pathlib import Path

from geospatial.reconstruct import feature_args, matching_args, ply_vertices


class ReconstructionTests(unittest.TestCase):
    def test_cuda_options(self):
        a = feature_args("colmap", "db", "images", True)
        self.assertEqual(a[a.index("--FeatureExtraction.use_gpu") + 1], "1")
        b = matching_args("colmap", "db", False)
        self.assertEqual(b[b.index("--FeatureMatching.use_gpu") + 1], "0")

    def test_ply_header(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "cloud.ply"
            p.write_bytes(b"ply\nformat binary_little_endian 1.0\nelement vertex 42\nend_header\n")
            self.assertEqual(ply_vertices(p), 42)
            p.write_bytes(b"not ply\n")
            with self.assertRaises(ValueError):
                ply_vertices(p)


if __name__ == "__main__":
    unittest.main()
