import unittest
from perception_profiles import (BASE_ROAD, INFRASTRUCTURE, WORLD_PROFILE, WORLD_MODEL,
                                 ALL_COCO, class_ids, model_for_profile, fps_for_profile)
from plate_demo import clip_box, readable_size, parse_ocr, synthetic_plate


class ProfilesTest(unittest.TestCase):
    def test_resolution_by_name(self):
        names = dict(enumerate(sorted(BASE_ROAD | INFRASTRUCTURE | {'cat'})))
        ids = class_ids(names, 'Traffic + infrastructure')
        self.assertEqual({names[i] for i in ids}, BASE_ROAD | INFRASTRUCTURE)
        self.assertIsNone(class_ids(names, ALL_COCO))
        self.assertEqual(class_ids(['cat','person'], 'People only'), [1])

    def test_unknown_or_missing_profile(self):
        with self.assertRaises(ValueError):
            class_ids(['person'], 'Infrastructure only')
        with self.assertRaises(ValueError):
            class_ids(['person'], 'typo')

    def test_model_switch_and_cap(self):
        self.assertEqual(model_for_profile('yolo11s.pt', WORLD_PROFILE), WORLD_MODEL)
        self.assertEqual(model_for_profile(WORLD_MODEL, 'People only'), 'yolo11s.pt')
        self.assertEqual(fps_for_profile(30, WORLD_PROFILE), 10)
        self.assertEqual(fps_for_profile(30, 'People only'), 30)


class PlateDemoTest(unittest.TestCase):
    def test_geometry(self):
        self.assertEqual(clip_box((-5,2,110,90),(100,80)),(0,2,100,80))
        self.assertTrue(readable_size((0,0,100,24)))
        self.assertFalse(readable_size((0,0,99,24)))
        self.assertEqual(synthetic_plate().size,(640,160))

    def test_ocr_threshold(self):
        head = 'conf\ttext\n'
        self.assertEqual(parse_ocr(head+'91\tDEMO\n82\t1234\n'),('DEMO 1234',82.0))
        self.assertEqual(parse_ocr(head+'92\tDEMO\n30\t1234\n'),(None,30.0))
        self.assertEqual(parse_ocr(head+'-1\t\n'),(None,None))


if __name__ == '__main__':
    unittest.main()
