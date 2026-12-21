import math
import numpy as np
from scipy.optimize import leastsq
hck = 14.387
maxfev = 500

# blackbody  ###############
def D(lam, T):
    q = np.exp(hck/(lam*T)) - 1
    b = np.power(lam, -3.0) / q
    return b 

def dDdT(lam, T):
    q = np.exp(hck/(lam*T)) - 1
    b = hck * np.power(lam, -4.0) * q / np.power(T*q, 2)
    return b 

# exponential in time ################
def E(k, tau):
    return np.exp(k*tau)

def dEdk(k, tau):
    return tau * np.exp(k*tau)

def dEdtau(k, tau):
    return k * np.exp(k*tau)

def model_exp(P, tlam):
    t,lam = tlam
    return _model_exp(P, t, lam)
def _model_exp(P, t, lam):
    T  = P[0]
    k  = P[1]
    t0 = P[2]
    tau = t - t0
    return D(lam,T) * E(k,tau)

def residuals_exp(P, tlam, fluxes):
    return model_exp(P, tlam)  - fluxes

def jacobian_exp(P, tlam, fluxes):
    t,lam = tlam
    T  = P[0]
    k  = P[1]
    t0 = P[2]
    tau = t - t0
    J = np.zeros((len(t), len(P)))
    J[:, 0] =  dDdT(lam,T) *      E(k,tau)
    J[:, 1] =     D(lam,T) *   dEdk(k,tau)
    J[:, 2] =    -D(lam,T) * dEdtau(k,tau)
    return J

def fit_exp(P_init, tlam, fluxes, verbose=False):
    npoint = len(fluxes)
    SST = np.sum((fluxes - np.mean(fluxes))**2)
    (P, cov, infodict, errmsg, ier) = \
        leastsq( residuals_exp, P_init, args = (tlam, fluxes), \
        Dfun=jacobian_exp, full_output=1)
    SSE = np.sum(residuals_exp(P, tlam, fluxes)**2)
    Rsq = float(SSE/SST)
    if Rsq > 0.35:
        return None
    dict = {'npoint':npoint, 'Rsq':Rsq, 'nfev':infodict['nfev'],
        'T': float(P[0]), 'k':float(P[1]), 't0':float(P[2])}
    if dict['k'] < 0.0: return None
    if dict['k'] > 2.0: return None
    dict['AIC'] = 100 + npoint*math.log(SSE/npoint) + 2*3
    return dict

if __name__ == "__main__":
    N = 20
    noise = 0.01
    t = np.random.uniform(-1, 3, N)      # times
    lam = np.random.uniform(0.3, 0.8, N) # wavelengths
    tlam = np.vstack((t, lam))
    P_true = [6, 0.1, 1]
    fluxes = model_exp(P_true, tlam) * (1 +  np.random.uniform(-noise, noise, N))
    P_init = [4, 0.2, 1]
    dict = fit_exp(P_init, tlam, fluxes)
    print('init:', P_init)
    print('true:', P_true)
    print('found: ', dict)
