import unittest
from types import SimpleNamespace
from integrated_detection import Detection
from perception_profiles import FUSION_PROFILE, ALL_COCO
from session_counter import SessionCounter


def sample(t,seq=1,attempt=1,labels=('person','car'),source='COCO'):
    return SimpleNamespace(received=t,sequence=seq,attempt=attempt,
                           model_times=((source,1.),),
                           detections=tuple(Detection((0,0,10,10),label,.8,source) for label in labels))


class SessionCounterTest(unittest.TestCase):
    def setUp(self):
        self.s=SessionCounter()

    def tick(self,t,r=None,live=True,attempt=1,open=True,profile=FUSION_PROFILE):
        self.s.update(t,live,attempt,r,profile,open)

    def test_wait_and_start(self):
        self.tick(0,live=False,open=False)
        self.assertIsNone(self.s.started)
        self.tick(1)
        self.assertTrue(self.s.active)
        self.assertEqual(self.s.people.samples,0)

    def test_sample_cadence_and_duplicates(self):
        self.tick(1,sample(1))
        self.tick(1.5,sample(1.5,2))
        self.tick(2,sample(2,3))
        self.tick(2.1,sample(2,3))
        self.assertEqual((self.s.people.total,self.s.vehicles.total,self.s.people.samples),(2,2,2))

    def test_peak_and_zero(self):
        self.tick(1,sample(1,labels=('person','person','car')))
        self.tick(2,sample(2,2,labels=()))
        self.assertEqual((self.s.people.total,self.s.people.peak,self.s.people.samples),(2,2,2))

    def test_coverage(self):
        self.tick(1,sample(1),profile='People only')
        self.assertEqual(self.s.people.total,1)
        self.assertEqual(self.s.vehicles.samples,0)
        self.tick(2,sample(2,2),profile=ALL_COCO)
        self.assertEqual(self.s.people.total,2)
        self.assertEqual(self.s.vehicles.total,1)

    def test_stale_and_wrong_attempt(self):
        self.tick(2,sample(0))
        self.tick(3,sample(3,2,attempt=2))
        self.assertEqual(self.s.people.samples,0)

    def test_pause_without_ending(self):
        self.tick(1,sample(1))
        self.tick(2,live=False)
        self.assertTrue(self.s.active)
        self.tick(3,sample(3,3))
        self.assertEqual(self.s.people.total,2)

    def test_end_retains_report(self):
        self.tick(1,sample(1))
        self.s.finish(3,'Disconnected by operator')
        self.tick(4,live=False,open=False)
        self.assertIn('Disconnected by operator',self.s.report(5))
        self.assertEqual(self.s.people.total,1)
        self.assertEqual(self.s.ended,3)

    def test_reader_restart_resets(self):
        self.tick(1,sample(1))
        self.tick(2,live=False,open=False)
        self.assertFalse(self.s.active)
        self.tick(3,sample(3,2,attempt=2,labels=()),attempt=2)
        self.assertEqual(self.s.people.total,0)
        self.assertEqual(self.s.people.samples,1)

    def test_unavailable_not_zero(self):
        self.tick(1,sample(1),profile='Infrastructure only')
        self.assertIn('Humans: not evaluated',self.s.report(2))
        self.assertIn('Road vehicles: not evaluated',self.s.report(2))

    def test_review_count_error(self):
        r=sample(1,labels=('person','person','car'))
        self.tick(1,r)
        self.assertTrue(self.s.review(r,FUSION_PROFILE,people=3,vehicles=2))
        self.assertIn('33.3%',self.s.people_review.report())
        self.assertIn('50.0%',self.s.vehicle_review.report())
        self.assertFalse(self.s.review(r,FUSION_PROFILE,people=3,vehicles=2))
        self.assertEqual(self.s.people_review.frames,1)

    def test_zero_reference_and_unreviewed(self):
        self.assertIn('N/A',self.s.people_review.report())
        r=sample(1)
        self.tick(1,r)
        self.s.review(r,FUSION_PROFILE,people=0)
        self.assertIn('zero reference total',self.s.people_review.report())
        self.assertIn('MAE 1.00',self.s.people_review.report())

    def test_review_coverage_and_reset(self):
        r=sample(1)
        self.tick(1,r,profile='People only')
        self.assertFalse(self.s.review(r,'People only',vehicles=1))
        self.assertTrue(self.s.review(r,'People only',people=1))
        self.tick(2,live=False,open=False)
        self.assertFalse(self.s.review(r,'People only',people=1))
        self.tick(3,sample(3,attempt=2),attempt=2)
        self.assertEqual(self.s.people_review.frames,0)

    def test_partial_coverage_report(self):
        self.tick(1,sample(1))
        self.assertEqual(self.s.vehicles.partial,1)
        self.assertIn('Partial vocabulary: 1/1',self.s.report(2))
