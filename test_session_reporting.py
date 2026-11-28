import csv
import tempfile
import unittest
from pathlib import Path
from session_counter import SessionCounter
from session_reporting import session_row, write_csv, dashboard, ReportRecorder


class SessionReportingTest(unittest.TestCase):
    def setUp(self):
        self.s=SessionCounter()
        self.s.update(10,True,1,None,'People only')

    def test_active_and_ended(self):
        row=session_row(self.s,13)
        self.assertEqual(row['duration_seconds'],3)
        self.assertIsNone(row['stop_utc'])
        self.assertIsNone(row['human_observations'])
        self.s.finish(15,'operator')
        row=session_row(self.s,30)
        self.assertEqual(row['duration_seconds'],5)
        self.assertEqual(row['end_reason'],'operator')
        self.assertIsNotNone(row['stop_utc'])

    def test_unavailable_and_zero(self):
        self.s.people.add(0)
        row=session_row(self.s,11)
        self.assertEqual(row['human_observations'],0)
        self.assertIsNone(row['vehicle_observations'])
        self.assertIsNone(row['human_review_error_percent'])

    def test_review(self):
        self.s.people_review.add(1,2,4)
        self.assertEqual(session_row(self.s,12)['human_review_error_percent'],50)

    def test_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'test.csv'
            write_csv(path,[session_row(self.s,11)])
            with path.open(encoding='utf-8-sig',newline='') as f:
                row=next(csv.DictReader(f))
            self.assertEqual(row['session_id'],self.s.session_id)
            self.assertEqual(row['vehicle_observations'],'')

    def test_dashboard(self):
        row=session_row(self.s,11)
        row.update(recording_sample_utc='2026-01-01T00:00:00+00:00',recording_elapsed_seconds=1)
        self.assertEqual(dashboard(row).size,(960,540))

    def test_no_session(self):
        with self.assertRaises(ValueError):
            session_row(SessionCounter(),0)

    def test_metadata_only_matching_session(self):
        r=ReportRecorder()
        r.session_id='different'
        r.metadata={'recording_start_utc':'example'}
        self.assertIsNone(r.export_row(self.s,11)['recording_start_utc'])
