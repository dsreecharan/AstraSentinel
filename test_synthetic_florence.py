"""No-model regression tests for full-resolution fictional demo isolation."""
import unittest
from types import SimpleNamespace
from PIL import Image
from demo_scene import scene
from demo_florence import SyntheticContextWorker, DEMO_SIZE, REQUEST
from florence_overlay import ContextWorker, Context, SIZE, NBYTES, decode_message, render_sample
from flight_console import Console
from demo_console import DemoConsole


class SyntheticFlorenceTest(unittest.TestCase):
    def test_factories(self):
        self.assertIs(Console.context_worker_factory, ContextWorker)
        self.assertIs(DemoConsole.context_worker_factory, SyntheticContextWorker)
        self.assertEqual(ContextWorker.input_size, (64,36))
        self.assertEqual(SyntheticContextWorker.input_size, (1280,720))

    def test_demo_sequence_only(self):
        worker = SyntheticContextWorker(None, None)
        primary = SimpleNamespace(sequence=42, frame_data=b'not used')
        payload = worker.request_payload(primary)
        self.assertEqual(len(payload), 8)
        self.assertEqual(REQUEST.unpack(payload), (42,))
        self.assertEqual(scene(42).size, DEMO_SIZE)
        self.assertEqual(scene(42).tobytes(), scene(42).tobytes())
        self.assertNotEqual(scene(42).tobytes(), scene(43).tobytes())
        self.assertEqual(worker.worker_command('python')[-1], '--synthetic-worker')

    def test_live_request_still_coarse(self):
        worker = ContextWorker(None,None)
        primary = SimpleNamespace(frame_data=bytes([1,2,3])*(1280*720))
        self.assertEqual(len(worker.request_payload(primary)), NBYTES)
        self.assertEqual(worker.worker_command('python')[-1], '--worker')

    def test_full_resolution_protocol_and_render(self):
        line = b'{"boxes":[["Plate mask",[100,100,200,125]]]}\n'
        with self.assertRaises(ValueError):
            decode_message(line)
        boxes = decode_message(line, DEMO_SIZE)
        image = Image.new('RGB', DEMO_SIZE, 'white')
        context = Context(SimpleNamespace(image=image), boxes, 100., DEMO_SIZE)
        rendered = render_sample(context)
        self.assertEqual(rendered.getpixel((150,110)), (0,0,0))
        self.assertEqual(image.getpixel((150,110)), (255,255,255))
        self.assertEqual(rendered.getpixel((300,300)), (255,255,255))


if __name__ == '__main__':
    unittest.main()
