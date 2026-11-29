import unittest
from datetime import datetime,timezone,timedelta
from types import SimpleNamespace
from time_watermark import clock,elapsed,preview_lines,report_lines


class TimeWatermarkTest(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(elapsed(3661.9),'01:01:01')
        self.assertEqual(elapsed(-1),'00:00:00')
        self.assertEqual(elapsed(90000),'25:00:00')

    def test_clock(self):
        stamp=datetime(2026,11,29,12,30,45,tzinfo=timezone(timedelta(hours=5,minutes=30)))
        self.assertEqual(clock(stamp),'2026-11-29 12:30:45 +0530')
        with self.assertRaises(ValueError):
            clock(stamp.replace(tzinfo=None))

    def test_frame_and_record_elapsed(self):
        s=SimpleNamespace(active=True,started=10.,started_wall=datetime(2026,11,29,tzinfo=timezone.utc),session_id='a')
        r=SimpleNamespace(active=True,started=12.,session_id='a')
        lines=preview_lines(s,r,15.9)
        self.assertEqual(lines[1:],('SESSION 00:00:05','REC 00:00:03'))
        self.assertEqual(preview_lines(s,r,11.)[1:],('SESSION 00:00:01',))
        r.session_id='b'
        self.assertEqual(preview_lines(s,r,15.9)[1:],('SESSION 00:00:05',))

    def test_idle(self):
        self.assertEqual(preview_lines(SimpleNamespace(active=False),None,10),())

    def test_report_sample_time(self):
        row={'recording_sample_utc':'2026-11-29T00:00:00+00:00',
             'recording_sample_local':'2026-11-29T05:30:00+05:30',
             'duration_seconds':65,'recording_elapsed_seconds':12}
        self.assertEqual(report_lines(row),('PC REPORT 2026-11-29 05:30:00 +0530',
                                            'SESSION 00:01:05  |  REC 00:00:12'))
        del row['recording_sample_local']
        self.assertIn('+0000',report_lines(row)[0])
