import unittest
from types import SimpleNamespace
from unittest.mock import patch
from inline_observations import frame_text, session_text
from session_counter import SessionCounter


class InlineObservationsTest(unittest.TestCase):
    def test_no_video(self):
        self.assertIn('Unavailable',frame_text(None,'People only',False,True))
        self.assertIn('Waiting',session_text(SessionCounter(),0))

    def test_raw_view(self):
        self.assertIn('select AI overlay',frame_text(None,'People only',True,False))

    def test_coverage(self):
        groups=(SimpleNamespace(count=0,coverage='partial vocabulary'),
                SimpleNamespace(count=None,coverage='not evaluated'),
                SimpleNamespace(count=0,coverage='full configured vocabulary'))
        summary=SimpleNamespace(groups=groups,hazard_note='Not a safety determination')
        with patch('inline_observations.display_summary',return_value=(summary,'Current')):
            text=frame_text(None,'People only',True,True)
        self.assertIn('Road vehicles 0 (partial)',text)
        self.assertIn('Infrastructure N/A',text)
        self.assertIn('Hazards 0',text)
        self.assertIn('Not a safety determination',text)

    def test_active_totals(self):
        session=SessionCounter()
        session.update(10,True,1,None,'People only')
        session.people.add(0)
        session.vehicles.add(4,partial=True)
        text=session_text(session,15)
        self.assertIn('Active | 00:00:05',text)
        self.assertIn('Human 0 (1 samples)',text)
        self.assertIn('Road vehicle 4 (1 samples, 1 partial)',text)
        self.assertIn('not unique',text)

    def test_ended_duration(self):
        session=SessionCounter()
        session.update(10,True,1,None,'People only')
        session.finish(70,'operator')
        text=session_text(session,1000)
        self.assertIn('Ended | 00:01:00',text)
        self.assertIn('Human N/A',text)
