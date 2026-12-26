import json, sys, math
import numpy as np
import matplotlib.pyplot as plt
from .BBB_bazin import fit_bazin, _model_bazin
from .BBB_exp import fit_exp, _model_exp
WL    = [0.380,     0.500,     0.620,     0.740,     0.880,     1.000, ]
BANDS = ['u',       'g',       'r'  ,     'i'  ,     'z'  ,     'y'    ]
color = ["#9900cc", "#3366ff", "#33cc33", "#ffcc00", "#ff0000", "#cc6600"]

def mag2flux(mag, magerr, magzpsci):
    # flux in microJ
    flux =  math.pow(10, (magzpsci-mag)/2.5)
    fluxerr = magerr * flux * 0.92  # ln(10)/2.5
    return (flux, fluxerr)

def D(lam, T):
    hck = 14.387
    q = np.exp(hck/(lam*T)) - 1
    b = np.power(lam, -3.0) / q
    return b

def g_minus_r(T):
    gband = 1
    rband = 2
    flux_ratio = D(WL[gband], T) / \
                 D(WL[rband], T)
    return -2.5 * math.log10(flux_ratio)

# The LSST bands
EXTCOEF   = {'u':4.145, 'g':3.237, 'r':2.273, 'i':1.684, 'z':1.323, 'y':1.088}

# Modify magnitude for extinction
def dustmag(mag, band, ebv):
    return mag - ebv*EXTCOEF[band]
def dustflux(flux, band, ebv):
    return flux*math.pow(10, ebv*EXTCOEF[band]/2.5)

class BBB():
    def __init__(self, survey, nforced=4, ebv=0.0, A=10000, T=8, t0=-6, kr=1, kf=0.1, verbose=False):
        self.is_lsst = (survey == 'LSST')
        self.ebv = ebv
        self.pexpit0 = [T, kr, t0]
        self.pbazin0 = [A, T, kr, kf, t0]
        self.nforced = nforced
        self.verbose = verbose
        np.seterr(all="ignore")

    def read_alert(self, alert):
        if self.is_lsst:
            objectId = alert['diaObject']['diaObjectId']
            sources  = alert['diaSourcesList']
            forced   = alert['diaForcedSourcesList']
            mjdkey   = 'midpointMjdTai'
            bandkey  = 'band'
        else:
            objectId = alert['objectId']
            sources  = [c for c in alert['candidates'] if 'candid' in c]
            forced   = alert['forcedphot']
            mjdkey   = 'mjd'
            bandkey  = 'fid'
    
        lc = {
            'objectId': objectId,
            'mjd_discovery': 0,
            't':        [],  # days after discovery
            'bandindex':[],  # index of the waveband
            'flux':     [],  # flux in microJ or nanoJ
            'fluxerr':  []
             }
        lc['TNS'] = alert.get('TNS', None)
    
        sources.sort(key = lambda c: c[mjdkey])
        lc['mjd_discovery'] = sources[0][mjdkey]
    
        if len(sources) < 5:
            return None
        if self.verbose:
            print('%s has %s' % (objectId, len(sources)))
        for c in sources:
            if self.is_lsst:
                # correct for extinction in case of LSST
                band = c['band']
                flux = dustflux(c['psfFlux'], band, self.ebv)
                lc['bandindex'].append(BANDS.index(band))
                (flux, fluxerr) = (flux, c['psfFluxErr'])
            else:
                lc['bandindex'].append(c['fid'])
                (flux, fluxerr) = mag2flux(c['magpsf'], c['sigmapsf'], c['magzpsci'])
    
            lc['t']      .append(c[mjdkey] - lc['mjd_discovery'])
            lc['flux']   .append(flux)
            lc['fluxerr'].append(fluxerr)
    
        lc['post_discovery'] = lc['t'][-1]
            
    # try to prepend with some forced phot points    
        forced.sort(key = lambda f: f[mjdkey])
    # see if we can find four forced phot points before first detection
        nforced = self.nforced
    
        nforced_found = 0
        for ii in range(len(forced)): # go backwards just past discovery
            i = len(forced)-ii-1
            f = forced[i]
            if f[mjdkey] < lc['mjd_discovery']:
                t = f[mjdkey]-lc['mjd_discovery']
                lc['t'].insert(0, t)
                if self.is_lsst:
                    # correct for extinction in case of LSST
                    band = f['band']
                    flux = dustflux(f['psfFlux'], band, self.ebv)
                    lc['bandindex'].insert(0, BANDS.index(f[bandkey]))
                    (flux, fluxerr) = (flux, f['psfFluxErr'])
                else:
                    lc['bandindex'].insert(0, f[bandkey])
                    (flux, fluxerr) = (f['forcediffimflux'], f['forcediffimfluxunc'])
                lc['flux'].insert(0, flux)
                lc['fluxerr'].insert(0, fluxerr)
                nforced_found += 1
                if nforced_found >= nforced:
                    break
        return lc
    
    def make_fit(self, alert):
        # extract the lightcurve as a time-wavelenght surface
        lc = self.lc = self.read_alert(alert)
        if not lc:
            return None
    
        tobs = lc['t']
        lobs = [WL[i] for i in lc['bandindex']]
        fobs = lc['flux']
        fobserr = lc['fluxerr']
        npoint = len(lc['t'])
        objectId = lc['objectId']
    
        dicte = fit_exp(self.pexpit0, np.vstack((tobs, lobs)), fobs, verbose=self.verbose)
        if dicte:
            if self.verbose:
                print('Expit: T= %.2f (g-r=%.3f), k=%.3f' % \
                    (dicte['T'], g_minus_r(dicte['T']), dicte['k']))
            dicte['post_discovery'] = lc['post_discovery']
            dicte['mjd_discovery'] = lc['mjd_discovery']
            try:
                dicte['tns_name'] = lc['TNS']['tns_prefix'] +' '+ lc['TNS']['tns_name']
            except:
                dicte['tns_name'] = ''
    
        dictb = fit_bazin(self.pbazin0, np.vstack((tobs, lobs)), fobs, verbose=self.verbose)
        if dictb:
            if self.verbose:
                print('Bazin: T=%.2f (g-r=%.3f), kr=%.3f, kf=%.3f' % \
                    (dictb['T'],  g_minus_r(dictb['T']), dictb['kr'], dictb['kf']))
            dictb['post_discovery'] = lc['post_discovery']
            dictb['mjd_discovery'] = lc['mjd_discovery']
            try:
                dictb['tns_name'] = lc['TNS']['tns_prefix'] +' '+ lc['TNS']['tns_name']
            except:
                dictb['tns_name'] = ''

            try:    # get peak information from fit
                maxq = 0
                maxwl = 0
                for wl in WL:
                    q = D(wl, dict['T'])
                    if q > maxq:
                        maxq = q
                        maxwl = wl
                tau = -math.log(dict['kf']/(dict['kr']-dict['kf'])) / dict['kr']
                dict['peakTime'] = dict['t0'] + tau
                dict['peakValue'] = _model_bazin(fit, dict['peakTime'], maxwl)
            except:
                pass

        if dicte:
            if dictb:
                if dicte['AIC'] < dictb['AIC']:
                    dict = dicte
                else:
                    dict = dictb
                    dict['k']    = dict['kr']
            else:
                dict = dicte
        elif dictb:
            dict = dictb
            dict['k']    = dict['kr']
        else:
            dict = None
    
        return dict

    def plot(self, alert, dictx, filename, size=5):

        lc = self.lc
        isbazin = (dictx and 'kr' in dictx)
        npoint = len(lc['t'])
        tobs = lc['t']
        fobs = lc['flux']
        fobserr = lc['fluxerr']
        
        plt.rcParams.update({'font.size': 8})
        fig = plt.figure(figsize=(size, size))
        ax = plt.subplot(1, 1, 1)
        ax.set_yscale('log')
        ax.scatter([0.0], [0.0], s = 180, marker = "D", color = 'black')
        trange = np.arange(min(tobs), max(tobs)+1, 1)
        
        for iwl in range(len(WL)):
            tobs_    = []
            fobs_    = []
            fobserr_ = []
            for i in range(npoint):
                if lc['bandindex'][i] == iwl:
                    tobs_.append(tobs[i])
                    fobs_.append(fobs[i])
                    fobserr_.append(fobserr[i])
            ax.errorbar(tobs_, fobs_, yerr=fobserr_, fmt='o', color=color[iwl], label=BANDS[iwl])
            w = np.array( [WL[iwl]]*len(trange) )
            if dictx:
                if isbazin:
                    fitb = [dictx['A'], dictx['T'], dictx['kr'], dictx['kf'], dictx['t0']]
                    ax.plot(trange, _model_bazin(fitb, trange, w), color=color[iwl])
                else:
                    fite = [dictx['T'], dictx['k'], dictx['t0']]
                    ax.plot(trange, _model_exp(fite, trange, w), color=color[iwl])
    
        fluxmin = max(1, np.min(fobs))
        fluxmax = np.max(fobs)
        m = math.log(fluxmin)
        M = math.log(fluxmax)
        # bracket with a bit of slack each side. Log version.
        ax.set_ylim([math.exp(1.1*m - 0.1*M), math.exp(1.1*M - .1*m)])
        ax.legend()
        if dictx and isbazin:
            left_text  = "%s Bazin" % lc['objectId']
            right_text ="T=%.1f kK (g-r=%.1f)\nkr=%.2f perday\nkf=%.2f perday"
            right_text = right_text % (dictx['T'], g_minus_r(dictx['T']), dictx['kr'], dictx['kf'])
        elif dictx:   # must be exp fit
            left_text  = "%s Exp" % lc['objectId']
            right_text ="T=%.1f kK (g-r=%.1f)\nk=%.2f perday"
            right_text = right_text % (dictx['T'], g_minus_r(dictx['T']), dictx['k'])
        else:
            left_text  = "%s" % lc['objectId']
            right_text = ''

        plt.title(left_text,  fontsize=12, loc='left')
        plt.title(right_text, fontsize=10, loc='right')
#        ax.plot([0.5,1.5], [fluxmin, fluxmin*math.exp(0.25)], color='black')
#        ax.text(0.8, fluxmin, '0.25 perday', fontsize=10)
    
        if filename:
            plt.savefig(filename)
            plt.close(fig)
        else:
            plt.show()
