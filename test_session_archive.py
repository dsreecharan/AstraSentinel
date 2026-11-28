import csv
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from session_archive import SessionArchive, session_stem
from session_counter import SessionCounter


class SessionArchiveTest(unittest.TestCase):
    def setUp(self):
        self.s=SessionCounter()
        self.s.update(10,True,1,None,'People only')
        self.s.started_wall=datetime(2026,11,29,0,0,0,tzinfo=timezone.utc)

    def end(self):
        self.s.finish(135,'operator')
        self.s.ended_wall=datetime(2026,11,29,0,2,5,tzinfo=timezone.utc)

    def test_name_windows_safe(self):
        with self.assertRaises(ValueError):
            session_stem(self.s)
        self.end()
        name=session_stem(self.s)
        self.assertIn('dur-00h02m05s',name)
        self.assertNotIn(':',name)
        self.assertTrue(name.endswith(self.s.session_id[:8]))

    def test_auto_summary_without_recording(self):
        with tempfile.TemporaryDirectory() as root:
            a=SessionArchive(self.s,root)
            stage=a.path
            self.assertTrue(stage.is_dir())
            self.s.people.add(4)
            self.end()
            a.finish(self.s,135)
            a.worker.join(5)
            self.assertFalse(a.worker.is_alive())
            self.assertFalse(stage.exists())
            with (a.path/(a.path.name+'_summary.csv')).open(encoding='utf-8-sig',newline='') as f:
                row=next(csv.DictReader(f))
            self.assertEqual(row['human_observations'],'4')
            self.assertEqual(row['status'],'ended')
            self.assertEqual(row['recording_status'],'Not requested')

    def test_multiple_segments_and_metadata(self):
        with tempfile.TemporaryDirectory() as root:
            a=SessionArchive(self.s,root)
            for name in ('rec001.mp4','rec001_timeline.csv','rec002.mp4','rec002_timeline.csv'):
                (a.path/name).write_text('fixture')
            a.recorder.session_id=self.s.session_id
            a.recorder.metadata={'recording_report_file':'rec002.mp4'}
            self.end()
            a.finish(self.s,135)
            a.worker.join(5)
            self.assertEqual(len(list(a.path.iterdir())),5)
            self.assertTrue(all(p.name.startswith(a.path.name+'_') for p in a.path.iterdir()))
            with (a.path/(a.path.name+'_summary.csv')).open(encoding='utf-8-sig',newline='') as f:
                self.assertEqual(next(csv.DictReader(f))['recording_report_file'],a.path.name+'_rec002.mp4')

    def test_active_export_and_final_replacement(self):
        with tempfile.TemporaryDirectory() as root:
            a=SessionArchive(self.s,root)
            self.assertTrue(a.save_active(self.s,11).exists())
            self.end()
            a.finish(self.s,135)
            a.worker.join(5)
            self.assertFalse((a.path/'summary.csv').exists())
            self.assertEqual(len(list(a.path.iterdir())),1)

    def test_distinct_sessions(self):
        with tempfile.TemporaryDirectory() as root:
            a=SessionArchive(self.s,root)
            other=SessionCounter()
            other.update(10,True,1,None,'People only')
            b=SessionArchive(other,root)
            self.assertNotEqual(a.path,b.path)

    def test_no_overwrite_destination(self):
        with tempfile.TemporaryDirectory() as root:
            a=SessionArchive(self.s,root)
            self.end()
            destination=Path(root)/session_stem(self.s)
            destination.mkdir()
            stage=a.path
            a.finish(self.s,135)
            a.worker.join(5)
            self.assertTrue((stage/'summary.csv').exists())
            self.assertIn('failed',a.status)
