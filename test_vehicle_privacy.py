import unittest
from types import SimpleNamespace
from PIL import Image
from vehicle_privacy import mask_vehicles, supports_vehicle_masks, sample_is_current

class VehiclePrivacyTests(unittest.TestCase):
    def test_masks_whole_vehicle_without_mutating(self):
        image=Image.new('RGB',(100,100),'white')
        result=mask_vehicles(image,[SimpleNamespace(label='car',box=(10,20,40,50)),
                                    SimpleNamespace(label='person',box=(60,60,80,80))])
        self.assertEqual(result.getpixel((20,30)),(0,0,0))
        self.assertEqual(image.getpixel((20,30)),(255,255,255))
        self.assertEqual(result.getpixel((70,70)),(255,255,255))

    def test_clipping_and_invalid_boxes(self):
        image=Image.new('RGB',(100,100),'white')
        result=mask_vehicles(image,[SimpleNamespace(label='truck',box=(-5,-5,10,10)),
                                    SimpleNamespace(label='bus',box=(80,80,70,90)),
                                    SimpleNamespace(label='car',box=(50,50,float('nan'),60))])
        self.assertEqual(result.getpixel((0,0)),(0,0,0))
        self.assertEqual(result.getpixel((80,80)),(255,255,255))

    def test_profiles(self):
        self.assertTrue(supports_vehicle_masks('People + vehicles'))
        self.assertTrue(supports_vehicle_masks('All COCO objects'))
        self.assertFalse(supports_vehicle_masks('People only'))
        self.assertFalse(supports_vehicle_masks('Infrastructure only'))
        self.assertFalse(supports_vehicle_masks('unknown'))

    def test_combined_display_age(self):
        self.assertTrue(sample_is_current(10.,10.5))
        self.assertFalse(sample_is_current(10.,11.1))
        self.assertFalse(sample_is_current(10.,9.))

if __name__=='__main__':
    unittest.main()
