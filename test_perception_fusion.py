import unittest
from integrated_detection import Detection, Settings, FusionBackend
from perception_fusion import box_iou, fuse, Cadence
from perception_profiles import FUSION_PROFILE, WORLD_PROFILE, model_for_profile


class FusionTest(unittest.TestCase):
    def test_iou(self):
        self.assertEqual(box_iou((0,0,10,10),(0,0,10,10)),1)
        self.assertEqual(box_iou((0,0,10,10),(10,10,20,20)),0)

    def test_same_label_primary_preferred(self):
        a=Detection((0,0,10,10),'car',.6,'COCO')
        b=Detection((0,0,10,10),'car',.9,'World')
        c=Detection((20,20,30,30),'car',.8,'World')
        e=Detection((0,0,10,10),'van',.7,'World')
        self.assertEqual(fuse((a,),(b,c,e)),(a,c,e))

    def test_invalid_boxes(self):
        self.assertEqual(fuse((Detection((10,0,0,10),'car',.8),),
                              (Detection((0,0,10,10),'car',float('nan')),)),())

    def test_cadence(self):
        c=Cadence(5)
        self.assertTrue(c.due(0.0))
        self.assertFalse(c.due(.1))
        self.assertTrue(c.due(.21))
        self.assertTrue(c.due(10))
        self.assertFalse(c.due(10))

    def test_exact_frame_and_no_stale_secondary(self):
        clock=[0.]
        seen=[]
        class Fake:
            description='fake'
            model_times=()
            def __init__(self,cfg): self.cfg=cfg
            def predict(self,frame):
                seen.append((self.cfg.category,frame))
                return (Detection((0,0,10,10),'smoke' if self.cfg.category==WORLD_PROFILE else 'person',.8),)
        backend=FusionBackend(Settings(category=FUSION_PROFILE),Fake,lambda:clock[0])
        first=object(); second=object()
        self.assertEqual(len(backend.predict(first)),2)
        self.assertEqual(seen[0][1],first)
        self.assertEqual(seen[1][1],first)
        clock[0]=.1
        self.assertEqual(len(backend.predict(second)),1)
        self.assertEqual(seen[-1][1],second)
        self.assertIn('not scheduled',backend.secondary_state)

    def test_secondary_failure_preserves_primary(self):
        class Fake:
            description='fake'
            def __init__(self,cfg): self.cfg=cfg
            def predict(self,frame):
                if self.cfg.category==WORLD_PROFILE: raise RuntimeError('test')
                return (Detection((0,0,10,10),'person',.8),)
        b=FusionBackend(Settings(category=FUSION_PROFILE),Fake)
        self.assertEqual(len(b.predict(object())),1)
        self.assertIn('unavailable',b.secondary_state)
        self.assertEqual(len(b.predict(object())),1)

    def test_fusion_model(self):
        self.assertEqual(model_for_profile('yolo11s.pt',FUSION_PROFILE),'yolo11s.pt')


if __name__=='__main__': unittest.main()
