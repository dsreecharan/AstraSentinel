import unittest
from types import SimpleNamespace
from PIL import Image
from florence_overlay import (Context, ContextWorker, SIZE, NBYTES, WIDTH, HEIGHT,
                              coarse_frame, decode_message, environmental_boxes, plate_masks,
                              visible, render_sample, valid_box)


class FlorenceOverlayTest(unittest.TestCase):
    def test_allowlist(self):
        self.assertEqual(environmental_boxes({'bboxes':[[1,2,10,12],[1,2,10,12]],
            'labels':['tree','person']}),(('Tree',(1,2,10,12)),))

    def test_no_free_text(self):
        self.assertEqual(environmental_boxes({'bboxes':[[0,0,20,20]],
            'labels':['DEMO 1234']}),())

    def test_invalid_boxes(self):
        for b in ([0,0,1,1],[0,0,65,20],[0,0,float('nan'),10],[False,0,10,10],[10,0,1,10]):
            self.assertFalse(valid_box(b))

    def test_schema(self):
        for v in (None,{}, {'bboxes':[],'labels':['tree']}):
            with self.assertRaises(ValueError):
                environmental_boxes(v)

    def test_coarse(self):
        data=bytes([20,40,60])*(WIDTH*HEIGHT)
        self.assertEqual(coarse_frame(data),bytes([20,40,60])*(SIZE[0]*SIZE[1]))
        self.assertEqual(len(coarse_frame(data)),NBYTES)

    def test_bad_frame(self):
        with self.assertRaises(ValueError):
            coarse_frame(b'x')

    def test_protocol(self):
        self.assertIsNone(decode_message(b'{"ready":true}\n'))
        self.assertEqual(decode_message(b'{"boxes":[["Plate mask",[1,2,10,12]]]}\n'),
                         (('Plate mask',(1,2,10,12)),))
        self.assertEqual(decode_message(b'{"boxes":[]}\n'),())

    def test_bad_protocol(self):
        for line in (b'',b'{"boxes":[["arbitrary",[1,2,10,12]]]}\n',
                     b'{"boxes":[],"caption":"text"}\n',b'{"boxes":[]}',b'{"boxes":1}\n'):
            with self.subTest(line=line),self.assertRaises(ValueError):
                decode_message(line)

    def test_visibility(self):
        p=SimpleNamespace(attempt=1,sequence=10,received=10.)
        r=Context(p,(),100.)
        frame=SimpleNamespace(sequence=11,received=12.)
        raw=('Live','',frame,0,1,11,())
        self.assertTrue(visible(r,raw,12.))
        self.assertFalse(visible(r,raw,14.))
        self.assertFalse(visible(r,('Live','',frame,0,2,11,()),12.))
        self.assertFalse(visible(r,('Retrying','',frame,0,1,11,()),12.))

    def test_future_sequence(self):
        r=Context(SimpleNamespace(attempt=1,sequence=12,received=10.),(),100.)
        frame=SimpleNamespace(sequence=11,received=10.)
        self.assertFalse(visible(r,('Live','',frame,0,1,11,()),10.))

    def test_render_does_not_modify_primary(self):
        image=Image.new('RGB',(128,72),'black')
        r=Context(SimpleNamespace(image=image),(('Tree',(5,5,20,20)),),100.)
        rendered=render_sample(r)
        self.assertEqual(image.getpixel((10,10)),(0,0,0))
        self.assertNotEqual(rendered.getpixel((10,10)),(0,0,0))
        self.assertEqual(rendered.size,image.size)

    def test_plate_mask_fixed_label(self):
        parsed = {'bboxes': [[1,2,10,12], [1,2,10,12], [2,3,12,15]],
                  'labels': ['vehicle registration plate', 'license plate', 'DEMO 1234']}
        self.assertEqual(plate_masks(parsed), (('Plate mask',(1,2,10,12)),))

    def test_plate_mask_empty_and_bad_geometry(self):
        self.assertEqual(plate_masks({'bboxes': [], 'labels': []}), ())
        self.assertEqual(plate_masks({'bboxes': [[0,0,1,1]],
                         'bboxes_labels': ['number plate']}), ())
        with self.assertRaises(ValueError):
            plate_masks({'bboxes': [[1,2,10,12]], 'labels': []})

    def test_plate_mask_opaque_and_nonmutating(self):
        original = Image.new('RGB',(128,72),'white')
        result = Context(SimpleNamespace(image=original),
                         (('Plate mask',(5,5,20,20)),),100.)
        rendered = render_sample(result)
        self.assertEqual(original.getpixel((25,25)), (255,255,255))
        self.assertEqual(rendered.getpixel((25,25)), (0,0,0))

    def test_idle_stop(self):
        w=ContextWorker(None,None)
        w.stop()
        self.assertEqual(w.snapshot(),('Stopped',None,False))
