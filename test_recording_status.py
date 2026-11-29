import unittest
from pathlib import Path
from types import SimpleNamespace
from recording_status import recording_note


def archive(path, status='Not recording', active=False, index=0, finished=False, archive_status='Active'):
    return SimpleNamespace(path=Path(path), finished=finished, status=archive_status,
                           recorder=SimpleNamespace(active=active,recording_index=index,status=status))


class RecordingStatusTest(unittest.TestCase):
    def test_idle(self):
        self.assertIn('Storage:',recording_note(None,None,False))
        self.assertIn('Connect video',recording_note(None,None,False))

    def test_current(self):
        self.assertIn('Ready to record',recording_note(archive('ACTIVE'),None,True))
        self.assertIn('Folder: ACTIVE',recording_note(archive('ACTIVE'),None,True))

    def test_recording(self):
        a=archive('ACTIVE','Recording aggregate replay',True,1)
        self.assertIn('Recording aggregate replay',recording_note(a,a,True))

    def test_encoding(self):
        a=archive('ACTIVE','Finalizing analytics replay',False,1)
        self.assertIn('Finalizing analytics replay',recording_note(a,a,True))

    def test_completed(self):
        a=archive('ACTIVE','Saved: rec001.mp4',False,1)
        self.assertIn('Saved: rec001.mp4',recording_note(a,a,True))

    def test_final_folder(self):
        a=archive('ACTIVE','Saved: rec001.mp4',False,1,True,'Finalizing session folder')
        self.assertIn('Finalizing session folder',recording_note(a,a,False))
        a.path=Path('FINAL'); a.status='Session saved: FINAL'
        self.assertIn('Folder: FINAL',recording_note(a,a,False))

    def test_latest_recording_preserved(self):
        a=archive('OLDER','Saved: rec001.mp4',False,1,True,'Session saved: OLDER')
        b=archive('NEW')
        self.assertIn('Folder: OLDER',recording_note(b,a,True))

    def test_error(self):
        a=archive('ACTIVE','Recording export failed: disk',False,1)
        self.assertIn('failed',recording_note(a,a,True))
        self.assertEqual(recording_note(None,None,False,'Archive error'),'Archive error')
