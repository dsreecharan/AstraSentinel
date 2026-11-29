import unittest
from unittest.mock import patch
from types import SimpleNamespace
import json
from fictional_ocr_demo import format_result, compare_fixture


def payload(a='DEMO 1234',b='DEMO 1234'):
    return {'tesseract':{'text':a,'ms':10.0},'florence':{'text':b,'ms':20.0}}


class FictionalOCRDemoTest(unittest.TestCase):
    def test_agreement(self):
        text=format_result(payload())
        self.assertEqual(text.count('Reference match'),2)
        self.assertIn('not verification',text)

    def test_wrong_agreement(self):
        text=format_result(payload('TEST','TEST'))
        self.assertEqual(text.count('Reference mismatch'),2)

    def test_abstention(self):
        self.assertIn('missing reading',format_result(payload(None)))
        self.assertIn('disagreement',format_result(payload('TEST')))

    def test_invalid(self):
        a=payload()
        a['florence']['ms']=float('nan')
        with self.assertRaises(ValueError):
            format_result(a)
        with self.assertRaises(ValueError):
            format_result({})

    def test_fixed_worker_command(self):
        with patch('fictional_ocr_demo.Path.is_file',return_value=True), \
             patch('fictional_ocr_demo.subprocess.run',return_value=SimpleNamespace(
                 returncode=0,stdout=json.dumps(payload()))) as run:
            self.assertIn('Reference match',compare_fixture(True))
            command=run.call_args.args[0]
            self.assertEqual(command[2:],['--fixed-worker','--cpu'])
            self.assertEqual(run.call_args.kwargs['env']['HF_HUB_OFFLINE'],'1')
