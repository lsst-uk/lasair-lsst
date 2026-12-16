import context
from skymaps import make_query
import unittest
from unittest import mock

class Skymap_query_test(unittest.TestCase):

    def test_neither(self):
        query = make_query()
        # ASSERT
        self.assertEqual(query, 'SELECT objects.diaObjectId, firstDiaSourceMjdTai, ra, decl, best_distance FROM objects LEFT JOIN sherlock_classifications ON objects.diaObjectId=sherlock_classifications.diaObjectId ')

    def test_mjdmin(self):
        query = make_query(mjdmin=60000)
        # ASSERT
        self.assertEqual(query, 'SELECT objects.diaObjectId, firstDiaSourceMjdTai, ra, decl, best_distance FROM objects LEFT JOIN sherlock_classifications ON objects.diaObjectId=sherlock_classifications.diaObjectId  WHERE lastDiaSourceMjdTai > 60000.000000 ')

    def test_mjdmax(self):
        query = make_query(mjdmax=61000)
        # ASSERT
        self.assertEqual(query, 'SELECT objects.diaObjectId, firstDiaSourceMjdTai, ra, decl, best_distance FROM objects LEFT JOIN sherlock_classifications ON objects.diaObjectId=sherlock_classifications.diaObjectId  WHERE lastDiaSourceMjdTai < 61000.000000 ')


    def test_both(self):
        query = make_query(mjdmin=60000, mjdmax=61000)
        # ASSERT
        self.assertEqual(query, 'SELECT objects.diaObjectId, firstDiaSourceMjdTai, ra, decl, best_distance FROM objects LEFT JOIN sherlock_classifications ON objects.diaObjectId=sherlock_classifications.diaObjectId  WHERE lastDiaSourceMjdTai BETWEEN 60000.000000 AND 61000.000000 ')

if __name__ == '__main__':
    import xmlrunner
    runner = xmlrunner.XMLTestRunner(output='test-reports')
    unittest.main(testRunner=runner)
