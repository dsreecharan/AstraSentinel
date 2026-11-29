import unittest
from PIL import Image
from dedicated_plate_inspector import locate_still

class DedicatedStillTest(unittest.TestCase):
    def test_consent_required(self):
        with self.assertRaises(PermissionError):
            locate_still(Image.new('RGB',(100,100)), 'cpu')

    def test_no_video_or_path_input(self):
        for value in ('video.mp4', 'rtmp://example.test/live', ['a.jpg','b.jpg']):
            with self.subTest(value=value), self.assertRaises(ValueError):
                locate_still(value, 'cpu', authorized=True)

    def test_device_validation(self):
        with self.assertRaises(ValueError):
            locate_still(Image.new('RGB',(100,100)), 'invalid', authorized=True)

if __name__=='__main__':
    unittest.main()
