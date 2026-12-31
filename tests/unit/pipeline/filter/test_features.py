import sys
import math
import context
import unittest.main
from unittest import TestCase
import json
sys.path.append('../../../../common')
import settings
sys.path.append('../../../../pipeline/filter')
sys.path.append('../../../../common/schema/' + settings.SCHEMA_VERSION)
from objects import schema as objectSchema
import features
from features import sherlock
#from features.FeatureGroup import FeatureGroup


class FeatureTest(TestCase):
    def test_pair_revisit_when_the_later_visit_is_bluer(self):
        # #704: the temperature guess was only assigned in the else branch of
        # compute_revisit, so a revisit whose later observation is in a bluer
        # band raised UnboundLocalError and the colour features were dropped.
        import alert.features.pair as pair_module

        alert = {
            'ebv': 0.0,
            'diaSourcesList': [
                {'psfFlux': 1000.0, 'midpointMjdTai': 60000.0, 'band': 'r'},
                {'psfFlux': 1200.0, 'midpointMjdTai': 60000.0 + 10.0 / (24 * 60), 'band': 'g'},
            ],
        }
        ret = pair_module.pair(alert, verbose=False).run()
        self.assertIsNotNone(ret['latestPairColourTemp'])
        self.assertEqual(ret['latestPairColourBands'], 'g-r')

    def test0_sherlock(self):
        # direct distance test
        alert = {
            'ebv': 0.0,
            'diaSourcesList': [
                {
                    'psfFlux':100000,    # mag is 18.9
                    'midpointMjdTai': 60000,
                    'band': 'g',
                },
            ],
            'annotations': {
                'sherlock': [ {
                    'classification': 'SN',
                    'best_distance' : 100  # 100 Mpc
                } ]
            }
        }
        groupModule = features.sherlock
        groupClass = groupModule.sherlock
        groupInst = groupClass(alert, verbose=True)
        ret = groupInst.run()
        self.assertAlmostEqual(ret['absMag'], -16.1, places=4)

    def test1_sherlock(self):
        # redshift z test
        alert = {
            'ebv': 0.0,
            'diaSourcesList': [
                {
                    'psfFlux':100000,    # mag is 18.9
                    'midpointMjdTai': 60000,
                    'band': 'g',
                },
            ],
            'annotations': {
                'sherlock': [ {
                    'classification': 'SN',
                    'z'             : 0.1
                } ]
            }
        }
        groupModule = features.sherlock
        groupClass = groupModule.sherlock
        groupInst = groupClass(alert, verbose=True)
        ret = groupInst.run()
        self.assertAlmostEqual(ret['absMag'], -19.31171245559691, places=4)

    def test2_sherlock(self):
        # negative flux test
        alert = {
            'ebv': 0.0,
            'diaSourcesList': [
                {
                    'psfFlux':-100000,
                    'midpointMjdTai': 60000,
                    'band': 'g',
                },
            ],
            'annotations': {
                'sherlock': [ {
                    'classification': 'SN',
                    'z'             : 0.1
                } ]
            }
        }
        groupModule = features.sherlock
        groupClass = groupModule.sherlock
        groupInst = groupClass(alert, verbose=True)
        ret = groupInst.run()
        self.assertIsNone(ret['absMag'])

if __name__ == '__main__':
    import xmlrunner
    runner = xmlrunner.XMLTestRunner(output='test-reports')
    unittest.main(testRunner=runner)
    unittest.main()
