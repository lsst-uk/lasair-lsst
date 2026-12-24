import unittest
import numpy as np
import context
from features.pair import compute_revisit

class TestPair(unittest.TestCase):
    def test_fit_gr(self):
        flux1 = 3200
        band1 = 'g'
        flux2 = 4000
        band2 = 'r'
        ret = compute_revisit(flux1, flux2, band1, band2)
        output = '%s = %.3f and Temp = %.3f' 
        output = output % (ret['colour_bands'], ret['colour_mag'], ret['colour_temp'])
        expected = 'g-r = 0.242 and Temp = 6.539'
        self.assertEqual(output, expected)

    def test_fit_rg(self):
        flux1 = 4000
        band1 = 'r'
        flux2 = 3200
        band2 = 'g'
        ret = compute_revisit(flux1, flux2, band1, band2)
        output = '%s = %.3f and Temp = %.3f' 
        output = output % (ret['colour_bands'], ret['colour_mag'], ret['colour_temp'])
        expected = 'g-r = 0.242 and Temp = 6.539'

if __name__ == '__main__':
    unittest.main()
