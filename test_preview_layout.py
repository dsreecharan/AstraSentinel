import unittest
from preview_layout import fit_video_size, use_combined_sample, split_recording_note


class PreviewLayoutTest(unittest.TestCase):
    def test_fullscreen_upscale(self):
        self.assertEqual(fit_video_size((1280,720),(1920,1080)),(1920,1080))

    def test_letterbox(self):
        self.assertEqual(fit_video_size((1280,720),(1920,1200)),(1920,1080))
        self.assertEqual(fit_video_size((1280,720),(800,400)),(711,400))

    def test_tiny_and_invalid(self):
        self.assertEqual(fit_video_size((1280,720),(1,1)),(1,1))
        with self.assertRaises(ValueError):
            fit_video_size((1280,720),(0,1))

    def test_background_never_holds_live(self):
        for mode in ('Raw video','AI overlay'):
            self.assertFalse(use_combined_sample(mode,True))
        self.assertTrue(use_combined_sample('Combined sample',True))
        self.assertFalse(use_combined_sample('Combined sample',False))

    def test_status_path(self):
        self.assertEqual(split_recording_note('Saved: rec001.mp4\nFolder: D:\\recordings\\ACTIVE'),
                         ('Saved: rec001.mp4','D:\\recordings\\ACTIVE'))
        self.assertEqual(split_recording_note('Archive error'),('Archive error',''))
