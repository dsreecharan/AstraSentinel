import unittest
from console_model_options import MODEL_OPTIONS, STANDARD_MODELS, model_selection
from perception_profiles import ALL_COCO, WORLD_MODEL, WORLD_PROFILE, FUSION_PROFILE
from custom_pt import CUSTOM_PT, CUSTOM_PROFILE
from open_images_pt import OIV7_MODEL

class ModelSelectionTest(unittest.TestCase):
    def test_standard_models(self):
        for model in STANDARD_MODELS:
            self.assertEqual(model_selection(model),(model,ALL_COCO))

    def test_local_profiles(self):
        for model in (CUSTOM_PT,OIV7_MODEL):
            self.assertEqual(model_selection(model),(model,CUSTOM_PROFILE))

    def test_experimental_models(self):
        self.assertEqual(model_selection(WORLD_MODEL),(WORLD_MODEL,WORLD_PROFILE))
        self.assertEqual(model_selection(FUSION_PROFILE),('yolo11s.pt',FUSION_PROFILE))

    def test_all_options_and_unknown(self):
        for model in MODEL_OPTIONS:
            self.assertEqual(len(model_selection(model)),2)
        with self.assertRaises(ValueError):
            model_selection('unknown.pt')

if __name__=='__main__':
    unittest.main()
