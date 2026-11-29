import unittest
import numpy as np
from PIL import Image
from plate_redaction_onnx import redact_image

class RedactionTest(unittest.TestCase):
    def test_opaque_region_and_no_mutation(self):
        source=Image.new('RGB',(608,608),'white')
        rows=np.array([[0,200,300,300,350,0,.9]])
        preview=redact_image(source,rows,1.,(0,0))
        self.assertEqual(preview.getpixel((250,325)),(0,0,0))
        self.assertEqual(source.getpixel((250,325)),(255,255,255))
        self.assertEqual(preview.getpixel((500,500)),(255,255,255))

    def test_low_score_ignored(self):
        source=Image.new('RGB',(608,608),'white')
        preview=redact_image(source,np.array([[0,200,300,300,350,0,.01]]),1.,(0,0))
        self.assertEqual(preview.getpixel((250,325)),(255,255,255))

    def test_bad_output_fails(self):
        source=Image.new('RGB',(608,608),'white')
        for rows in (np.zeros((1,6)),np.array([[0,1,2,3,4,1,.9]]),np.full((1,7),np.nan)):
            with self.assertRaises(RuntimeError):
                redact_image(source,rows,1.,(0,0))

if __name__=='__main__':
    unittest.main()
