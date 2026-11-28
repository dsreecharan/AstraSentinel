import unittest
from types import SimpleNamespace
from integrated_detection import Detection
from perception_profiles import FUSION_PROFILE,WORLD_PROFILE,ALL_COCO
from situational_awareness import summarize,display_summary


def d(label,source='COCO'):
    return Detection((0,0,10,10),label,.8,source)


def result(*detections,engines=('COCO',)):
    return SimpleNamespace(detections=detections,model_times=tuple((e,10.) for e in engines))


class AwarenessTest(unittest.TestCase):
    def test_combined_frame(self):
        s=summarize(result(d('car'),d('smoke','World'),d('traffic cone','World'),engines=('COCO','World')),FUSION_PROFILE)
        self.assertEqual([g.count for g in s.groups],[1,1,1])
        self.assertIn('review',s.hazard_note)

    def test_world_skipped(self):
        s=summarize(result(d('car')),FUSION_PROFILE)
        self.assertEqual(s.groups[0].count,1)
        self.assertIsNone(s.groups[2].count)
        self.assertIn('not evaluated',s.hazard_note)

    def test_zero_is_not_safe(self):
        s=summarize(result(engines=('World',)),WORLD_PROFILE)
        self.assertEqual(s.groups[2].count,0)
        self.assertIn('does not establish safe',s.hazard_note)

    def test_filtered_profile(self):
        s=summarize(result(d('person')), 'People only')
        self.assertTrue(all(g.count is None for g in s.groups))

    def test_all_coco(self):
        s=summarize(result(d('bicycle'),d('fire hydrant')),ALL_COCO)
        self.assertEqual([g.count for g in s.groups],[1,1,None])

    def test_no_unexecuted_source(self):
        s=summarize(result(d('fire','World')),FUSION_PROFILE)
        self.assertIsNone(s.groups[2].count)

    def test_invalid_detection(self):
        s=summarize(result(Detection((10,10,0,0),'car',.9,'COCO')),FUSION_PROFILE)
        self.assertEqual(s.groups[0].count,0)

    def test_pause_and_stale(self):
        r=result(d('car'))
        for live,frozen,overlay in [(False,False,True),(True,True,True),(True,False,False)]:
            self.assertIsNone(display_summary(r,FUSION_PROFILE,live,frozen,overlay)[0])
        self.assertIsNone(display_summary(None,FUSION_PROFILE,True,False,True)[0])
        self.assertIsNotNone(display_summary(r,FUSION_PROFILE,True,False,True)[0])

    def test_missing_engine_metadata(self):
        self.assertIsNone(display_summary(result(engines=()),FUSION_PROFILE,True,False,True)[0])


if __name__=='__main__':
    unittest.main()
