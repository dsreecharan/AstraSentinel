import tempfile
from pathlib import Path
import unittest
from aircraft_replay import load_replay, display_value, chart_segments


class ReplayTest(unittest.TestCase):
    def load(self,text):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'test.csv'
            p.write_text(text,encoding='utf-8')
            return load_replay(p)

    def test_relative_clock_and_seek(self):
        r=self.load('OSD.flyTime,OSD.height\n10,1\n10.1,2\n10.2,3\n')
        self.assertAlmostEqual(r.duration,.2)
        self.assertEqual(r.sample(.15)['OSD.height'],2)

    def test_invalid_clock(self):
        for data in ('0,1\n0,2\n','1,1\n0,2\n','nan,1\n','-1,1\n'):
            with self.assertRaises(ValueError):
                self.load('OSD.flyTime,OSD.height\n'+data)

    def test_gap(self):
        r=self.load('OSD.flyTime,OSD.height\n0,1\n0.1,2\n0.2,3\n2,4\n')
        self.assertIsNone(r.sample(1))
        self.assertEqual(r.sample(2)['OSD.height'],4)

    def test_missing_and_zero(self):
        r=self.load('OSD.flyTime,GIMBAL.roll\n0,0\n0.1,0\n')
        self.assertIn('unverified',display_value(r,'GIMBAL.roll',r.sample(0)))
        self.assertEqual(display_value(r,'OSD.height',r.sample(0)),'N/A')

    def test_wrap(self):
        r=self.load('OSD.flyTime,OSD.yaw\n0,179\n0.1,-179\n')
        self.assertEqual(len(chart_segments(r,'OSD.yaw')),2)

    def test_private_fields(self):
        r=self.load('OSD.flyTime,OSD.latitude,RECOVER.aircraftSerial\n0,17.123456,SECRET\n')
        self.assertNotIn('17.123456',str(r))
        self.assertNotIn('SECRET',str(r))

    def test_empty(self):
        for data in ('OSD.flyTime\n','OSD.height\n1\n'):
            with self.assertRaises(ValueError):
                self.load(data)
