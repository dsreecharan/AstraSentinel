import csv
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from recording_export import export_ready, export_recording


class RecordingExportTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.source=self.root/'ACTIVE_session'
        self.source.mkdir()
        self.dest=self.root/'exports'
        self.dest.mkdir()
        self.rec=SimpleNamespace(active=False,worker=None,rows=[{'session_id':'abcd1234xyz','human_observations':4}],
            recording_index=1,session_id='abcd1234xyz',
            metadata={'recording_report_file':'rec001.mp4','recording_start_utc':'2026-11-29T00:00:00+00:00',
                      'recording_stop_utc':'2026-11-29T00:00:05+00:00','recording_duration_seconds':5})
        self.a=SimpleNamespace(recorder=self.rec,worker=None,finished=False,status='Active',
                               path=self.source,session_id=self.rec.session_id)
        for name in ('rec001.mp4','rec001_timeline.csv','private.png'):
            (self.source/name).write_bytes(b'fixture')

    def test_ready(self):
        self.assertTrue(export_ready(self.a))
        self.assertFalse(export_ready(None))
        self.rec.active=True
        self.assertFalse(export_ready(self.a))

    def test_pending(self):
        self.rec.worker=SimpleNamespace(is_alive=lambda:True)
        self.assertFalse(export_ready(self.a))

    def test_missing(self):
        (self.source/'rec001.mp4').unlink()
        self.assertFalse(export_ready(self.a))

    def test_export(self):
        p=export_recording(self.a,self.dest)
        self.assertIn('dur-00h00m05s',p.name)
        self.assertEqual(len(list(p.iterdir())),3)
        self.assertFalse((p/'private.png').exists())
        with (p/(p.name+'_summary.csv')).open(encoding='utf-8-sig') as f:
            row=next(csv.DictReader(f))
        self.assertEqual(row['human_observations'],'4')
        self.assertEqual(row['recording_report_file'],p.name+'.mp4')
        self.assertTrue((self.source/'rec001.mp4').exists())

    def test_no_overwrite(self):
        p=export_recording(self.a,self.dest)
        with self.assertRaises(FileExistsError):
            export_recording(self.a,self.dest)
        self.assertTrue(p.is_dir())

    def test_nested_destination(self):
        with self.assertRaises(ValueError):
            export_recording(self.a,self.source)

    def test_final_archive(self):
        self.a.finished=True
        self.a.status='Session saved: example'
        for name in ('rec001.mp4','rec001_timeline.csv'):
            (self.source/name).rename(self.source/(self.source.name+'_'+name))
        self.assertTrue(export_ready(self.a))
        self.assertTrue(export_recording(self.a,self.dest).is_dir())

    def test_failed_finalize(self):
        self.a.finished=True
        self.a.status='Archive finalization failed'
        self.assertFalse(export_ready(self.a))

    def test_copy_failure(self):
        with patch('recording_export.shutil.copy2',side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                export_recording(self.a,self.dest)
        self.assertEqual(list(self.dest.iterdir()),[])
