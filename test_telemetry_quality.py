import unittest
import tempfile
from pathlib import Path
from telemetry_quality import number,timestamp,timing,stats,audit,angular_difference,read_audit


class TelemetryQualityTest(unittest.TestCase):
    def test_numeric(self):
        self.assertEqual(number('0'),0)
        for x in ('','nan','inf',None,'bad'):
            self.assertIsNone(number(x))

    def test_wall_clock(self):
        self.assertIsNone(timestamp('2026-01-01T00:00:00'))
        self.assertEqual(timestamp('2026-01-01T00:00:00Z'),timestamp('2026-01-01T05:30:00+05:30'))

    def test_intervals(self):
        t=timing([0,.1,.2,.2,.1,None,1,1.5])
        self.assertEqual(t['duplicates'],1)
        self.assertEqual(t['backwards'],1)
        self.assertEqual(t['median_rate_hz'],10)
        self.assertEqual(t['gaps_over_twice_median'],1)

    def test_circular(self):
        self.assertAlmostEqual(abs(stats([179,-179],True)['circular_mean_deg']),180)
        self.assertEqual(angular_difference(-179,179),2)

    def test_missing_zero(self):
        self.assertTrue(stats([0,0])['all_zero'])
        self.assertFalse(stats([None])['all_zero'])
        self.assertEqual(stats([0,None])['missing_or_invalid'],1)

    def test_private_fields_not_exported(self):
        r=audit([{'OSD.latitude':'17.123456','OSD.longitude':'78.123456','RECOVER.aircraftSerial':'SECRET'}],
                ['OSD.latitude','OSD.longitude','RECOVER.aircraftSerial'])
        self.assertEqual(r['gps_coordinate_pairs_plausible'],1)
        self.assertNotIn('17.123456',str(r))
        self.assertNotIn('SECRET',str(r))

    def test_warning(self):
        r=audit([{'OSD.height':'-1','BATTERY.temperature':'0','BATTERY.chargeLevel':'0'}],
                ['OSD.height','BATTERY.temperature','BATTERY.chargeLevel'])
        self.assertTrue(any('Negative relative' in w for w in r['warnings']))
        self.assertTrue(any('all zero' in w for w in r['warnings']))

    def test_csv(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'fixture.csv'
            p.write_text('OSD.flyTime,OSD.height\n0,0\n0.1,1\n',encoding='utf-8')
            self.assertEqual(read_audit(p)['samples'],2)
            p.write_text('OSD.flyTime\n',encoding='utf-8')
            with self.assertRaises(ValueError):
                read_audit(p)
