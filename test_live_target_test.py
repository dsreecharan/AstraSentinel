import unittest
from types import SimpleNamespace
from live_target_test import target_current, Sample, TargetWorker


class TargetTest(unittest.TestCase):
    def test_freshness(self):
        primary=SimpleNamespace(attempt=3,sequence=10,received=100.)
        sample=Sample(primary,None,True,10.)
        frame=SimpleNamespace(sequence=11,received=100.2)
        self.assertTrue(target_current(sample,('Live','',frame,0,3),100.3))
        self.assertFalse(target_current(sample,('Live','',frame,0,4),100.3))
        self.assertFalse(target_current(sample,('Live','',frame,0,3),101.5))
        self.assertFalse(target_current(sample,('Idle','',frame,0,3),100.3))

    def test_stop(self):
        worker=TargetWorker(None,None)
        worker.stop()
        self.assertEqual(worker.snapshot(),('Off',None))

    def test_marker(self):
        import cv2
        import numpy as np
        from live_target_test import detector, find_target, MARKER_ID
        if not hasattr(cv2,'aruco') or not hasattr(cv2.aruco,'ArucoDetector'):
            self.skipTest('ArUco API not available')
        dictionary=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        backend=detector()
        for marker_id in (MARKER_ID,18):
            scene=np.full((320,320,3),255,dtype=np.uint8)
            marker=cv2.aruco.generateImageMarker(dictionary,marker_id,200)
            scene[60:260,60:260,:]=marker[:,:,None]
            self.assertEqual(find_target(scene,backend) is not None,marker_id==MARKER_ID)
        self.assertIsNone(find_target(np.full((320,320,3),255,dtype=np.uint8),backend))


if __name__=='__main__':
    unittest.main()
