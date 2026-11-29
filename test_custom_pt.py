import unittest
from custom_pt import validated_names

class CustomPTTest(unittest.TestCase):
    def test_general_classes(self):
        self.assertEqual(validated_names({0:'car'}),{0:'car'})
        self.assertEqual(validated_names(['person','bus']),{0:'person',1:'bus'})

    def test_reject_unsupported_or_unknown(self):
        for names in (None,{}, {0:'license plate'}, {0:'face'}, {0:'car',1:'registration'}, {1:'car'}, {0:'car',1:'car'}, {True:'car'}, {'0':'car'}):
            with self.subTest(names=names):
                with self.assertRaises(ValueError):
                    validated_names(names)

if __name__=='__main__':
    unittest.main()
