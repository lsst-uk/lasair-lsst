import context
import skymaps
import unittest
from unittest import mock

class Skymap_query_test(unittest.TestCase):

    def test_mjdmin(self):
        query = make_query(mjdmin=60000, mjdmax=None)
        print(query)
        # ASSERT
        self.assertEqual(query, 'hello')

if __name__ == '__main__':
    import xmlrunner
    runner = xmlrunner.XMLTestRunner(output='test-reports')
    unittest.main(testRunner=runner)
