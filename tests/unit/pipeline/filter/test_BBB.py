import unittest
import numpy as np
import context
from features.BBB_exp import model_exp, fit_exp
from features.BBB_bazin import model_bazin, fit_bazin

class TestBBB(unittest.TestCase):
    def test_fit_exp(self):
        np.random.seed(42)
        N = 20
        noise = 0.1
        t = np.random.uniform(-1, 5, N)
        lam = np.random.uniform(0.3, 0.8, N)
        tlam = np.vstack((t, lam))
        P_true = [6, 0.1, 1]
        fluxes = model_exp(P_true, tlam) * (
            1 + np.random.uniform(-noise, noise, N)
        )
        P_init = [4, 0.2, 1]
        ret = fit_exp(P_init, tlam, fluxes)
        output = 'T = %.4f, k = %.4f, t0 = %.4f, Rsq = %.4f'
        output = output % (ret['T'], ret['k'], ret['t0'], ret['Rsq'])
        expected = 'T = 5.9101, k = 0.0961, t0 = 0.2698, Rsq = 0.0260'
        self.assertEqual(output, expected)

    def test_fit_bazin(self):
        np.random.seed(42)
        N = 20
        noise = 0.01
        t = np.random.uniform(-1, 10, N)
        lam = np.random.uniform(0.3, 0.8, N)
        tlam = np.vstack((t, lam))
        P_true = [10, 6, 0.4, 0.2, 1]
        fluxes = model_bazin(P_true, tlam) * (1 + np.random.uniform(-noise, noise, N)
        )
        P_init = [100, 8, 0.7, 0.3, 2]
        ret = fit_bazin(P_init, tlam, fluxes)
        output = 'A = %.1f, T = %.4f, kr = %.4f, kf = %.4f, t0 = %.4f, Rsq = %.4f' 
        output = output % (ret['A'], ret['T'], ret['kr'], ret['kf'], ret['t0'], ret['Rsq'])
        expected = 'A = 10.2, T = 5.9729, kr = 0.3948, kf = 0.1951, t0 = 0.8430, Rsq = 0.0001'
        self.assertEqual(output, expected)

if __name__ == '__main__':
    unittest.main()

