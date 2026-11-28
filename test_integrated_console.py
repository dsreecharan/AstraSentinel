import time
import unittest
from types import SimpleNamespace
from flight_console import valid_result
from integrated_feed import Frame

class ConsoleTest(unittest.TestCase):
    def test_valid_result(self):
        frame=Frame(12,9.8,b''); result=SimpleNamespace(attempt=3,sequence=11,received=9.7)
        raw=('Live','',frame,30,3,12,())
        self.assertTrue(valid_result(raw,result,10))
        self.assertFalse(valid_result(('Retrying',*raw[1:]),result,10))
        self.assertFalse(valid_result(raw,result,11))
        self.assertFalse(valid_result((*raw[:4],4,*raw[5:]),result,10))
        self.assertFalse(valid_result(raw,SimpleNamespace(attempt=3,sequence=13,received=9.7),10))

if __name__=='__main__': unittest.main()
