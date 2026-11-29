import unittest
from custom_vehicle_onnx import vehicle_names, input_size

class VehicleONNXTest(unittest.TestCase):
    def test_vehicle_classes(self):
        self.assertEqual(vehicle_names("{0: 'car'}"), {0:'car'})
        self.assertEqual(vehicle_names(['car','bus']), {0:'car',1:'bus'})

    def test_reject_unknown_classes(self):
        for names in (None, {}, ['license plate'], ['car','registration'], ['person'], {3:'car'}, {0:'car',1:'car'}):
            with self.subTest(names=names), self.assertRaises(ValueError):
                vehicle_names(names)

    def test_input_dimensions(self):
        self.assertEqual(input_size([1,3,640,640],960),(640,640))
        self.assertEqual(input_size(['batch',3,'h','w'],640),(640,640))
        for shape in ([2,3,640,640],[1,640,640,3],[1,3,641,640]):
            with self.subTest(shape=shape), self.assertRaises(ValueError):
                input_size(shape,640)

if __name__=='__main__':
    unittest.main()
