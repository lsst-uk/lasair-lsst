import math
import numpy as np
from scipy.optimize import leastsq
hck = 14.387

# blackbody  ###############
def D(lam, T):
    q = np.exp(hck/(lam*T)) - 1
    b = np.power(lam, -3.0) / q
    return b 

def dDdT(lam, T):
    q = np.exp(hck/(lam*T)) - 1
    b = hck * np.power(lam, -4.0) * q / np.power(T*q, 2)
    return b 

# bazin in time ################
def B(kr, kf, tau):
    r = np.exp(-kr*tau)
    f = np.exp(-kf*tau)
    return f/(1+r)

def dBdkr(kr, kf, tau):
    r = np.exp(-kr*tau)
    f = np.exp(-kf*tau)
    return tau * r * f / np.power(1+r, 2)

def dBdkf(kr, kf, tau):
    r = np.exp(-kr*tau)
    f = np.exp(-kf*tau)
    return -tau * f/(1 + r)

def dBdtau(kr, kf, tau):
    r = np.exp(-kr*tau)
    f = np.exp(-kf*tau)
    return f*((kr-kf)*r - kf)/ np.power(1+r, 2)

def model_bazin(P, tlam):
    t,lam = tlam
    return _model_bazin(P, t, lam)
def _model_bazin(P, t, lam):
    A  = P[0]
    T  = P[1]
    kr = P[2]
    kf = P[3]
    t0 = P[4]
    tau = t - t0
    return A * D(lam,T) * B(kr, kf, tau)

def residuals_bazin(P, tlam, fluxes):
    return model_bazin(P, tlam)  - fluxes

def jacobian_bazin(P, tlam, fluxes):
    t,lam = tlam
    A  = P[0]
    T  = P[1]
    kr = P[2]
    kf = P[3]
    t0 = P[4]
    tau = t - t0
    J = np.zeros((len(t), len(P)))
    J[:, 0] =         D(lam,T) *      B(kr,kf,tau)
    J[:, 1] =  A * dDdT(lam,T) *      B(kr,kf,tau)
    J[:, 2] =  A *    D(lam,T) *  dBdkr(kr,kf,tau)
    J[:, 3] =  A *    D(lam,T) *  dBdkf(kr,kf,tau)
    J[:, 4] = -A *    D(lam,T) * dBdtau(kr,kf,tau)
    return J

def fit_bazin(P_init, tlam, fluxes, verbose=False):
    npoint = len(fluxes)
    SST = np.sum((fluxes - np.mean(fluxes))**2)
    (P, cov, infodict, errmsg, ier) = \
        leastsq( residuals_bazin, P_init, args = (tlam, fluxes), \
        Dfun=jacobian_bazin, full_output=1)
    SSE = np.sum(residuals_bazin(P, tlam, fluxes)**2)
    Rsq = float(SSE/SST)
    if Rsq > 0.35:
        return None
    npoint = len(fluxes)
    dict = {'npoint':npoint, 'Rsq':Rsq, 'nfev':infodict['nfev'],
        'A':float(P[0]), 'T': float(P[1]), 'kr':float(P[2]), 'kf':float(P[3]), 't0':float(P[4])}
    if dict['kr'] < 0.0: return None
    if dict['kf'] < 0.0: return None
    if dict['kr'] > 15 : return None
    if dict['kf'] > 2.0: return None
    dict['AIC'] = 100 + npoint*math.log(SSE/npoint) + 2*5
    return dict
