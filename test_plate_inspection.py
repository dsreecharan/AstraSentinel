import tempfile
import unittest
from pathlib import Path
from PIL import Image
from plate_inspection import assess, load_still, normalize_candidates, synthetic_scene


class InspectionTest(unittest.TestCase):
    def test_fixture_geometry(self):
        image,box=synthetic_scene()
        self.assertEqual(image.size,(1000,600))
        q=assess(image,box)
        self.assertEqual((q.width,q.height),(640,160))
        self.assertTrue(q.eligible,q.issues)

    def test_small_crop(self):
        image,box=synthetic_scene()
        self.assertIn('Insufficient original pixels',assess(image,(0,0,20,20)).issues)

    def test_blank_crop(self):
        q=assess(Image.new('RGB',(200,80),'black'),(0,0,200,80))
        self.assertFalse(q.eligible)
        self.assertIn('Low contrast',q.issues)
        self.assertIn('Low edge detail',q.issues)

    def test_invalid_crop(self):
        with self.assertRaises(ValueError):
            assess(Image.new('RGB',(20,20)),(10,10,5,5))

    def test_candidates(self):
        image=Image.new('RGB',(100,100))
        result=normalize_candidates(image,[((-5,0,20,20),.4),((10,10,30,30),.8),
                                           ((5,5,0,0),.9),((0,0,20,20),float('nan'))])
        self.assertEqual(result,[((10,10,30,30),.8),((0,0,20,20),.4)])

    def test_requires_consent(self):
        with self.assertRaises(PermissionError):
            load_still('anything.jpg')

    def test_load_still(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test.png'
            Image.new('L',(200,100)).save(p)
            self.assertEqual(load_still(p,authorized=True).mode,'RGB')
            with self.assertRaises(ValueError):
                load_still(Path(tmp),authorized=True)


if __name__=='__main__':
    unittest.main()
