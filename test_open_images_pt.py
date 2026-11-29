import unittest
from open_images_pt import oiv7_names

class OpenImagesTest(unittest.TestCase):
    def setUp(self):
        self.names={42:'Bicycle',73:'Bus',90:'Car',342:'Motorcycle',381:'Person',558:'Truck'}

    def test_normalizes_and_filters(self):
        names={**self.names,3:'Airplane',6:'Ambulance',500:'Human face',501:'Vehicle registration plate',502:'Human body'}
        self.assertEqual(oiv7_names(names),{42:'bicycle',73:'bus',90:'car',342:'motorcycle',381:'person',558:'truck',3:'airplane',6:'ambulance'})

    def test_missing_or_duplicate_classes(self):
        for names in ({0:'Car'}, {**self.names,1:'CAR'}, None, {**self.names,'1':'Boat'}):
            with self.subTest(names=names):
                with self.assertRaises(ValueError):
                    oiv7_names(names)

if __name__=='__main__':
    unittest.main()
