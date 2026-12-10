"""
Checks the directory of MMA alerts for those we haven't seen before
then tries to insert it into the database

Usage:
    readLVK.py [--minmjd=minmjd]
              [--maxmjd=maxmjd]
              [--namespace=namespace]

Options:
    --minmjd=minmjd         Choose all skymaps older than this MJD
    --maxmjd=maxmjd         Choose all skymaps younger than this MJD
    --namespace=namespace   LVK or ICC or ICGB
"""
import os, sys
import json
import io
import yaml
from yaml import CLoader as Loader
import base64
import traceback
import time
import numpy as np

from mocpy import MOC, WCS
import astropy.units as u
import astropy_healpix as ah
from astropy.table import QTable
import matplotlib.pyplot as plt
from datetime import datetime, timedelta

sys.path.append('../../../common')
import settings
from src import db_connect, skymaps

def insert_mma_alert(database, namespace, dir, event_id, version):
    """ Deals with a given skymap
        Returns message if not ingested, else returns empty string
    """
    # open the meta.yaml file
    datadir = '%s/%s/%s' % (dir, event_id, version)
    f = open(datadir + '/meta.yaml')
    data = yaml.load(f, Loader=Loader)
    f.close()

    # the handle function is different depending on which type of event
    result = handle_yaml.handle(data)

    event_tai = result['event_tai']
    event_date = mjd2date(event_tai)

    # Areas of the 10%, 50%, and 90% contours in sq degrees
    area10 = data['EXTRA']['area10']
    area50 = data['EXTRA']['area50']
    area90 = data['EXTRA']['area90']
    if area90 > settings.MMA_MAX_AREA:
        message = f'Skymap 90 area {area90} is too large compared with limit {settings.MMA_MAX_AREA}'
        return message

    if namespace == 'LVK':
        distmean = float(data['HEADER']['DISTMEAN'])
        if distmean > settings.LVK_MAX_DISTANCE:
            message = f'DISTMEAN {distmean} is too large compared with limit {settings.LVK_MAX_DISTANCE}'
            return message

        params_dict = result['params']['classification']
        prob_ns = params_dict.get('BNS', 0) + params_dict.get('NSBH', 0)
        if prob_ns < settings.LVK_PROB_NS:
            message = f'Prob NS {prob_ns} is too small compared with limit {settings.LVK_PROB_NS}'
            return message
        far = float(result['params']['far'])
        print(f'area {area90} distmean {distmean} prob_ns {prob_ns} far {far}')

    far = float(result['params']['far'])
    if far > settings.MMA_MAX_FAR:
        message = f'FAR {far} is too large compared with limit {settings.MMA_MAX_FAR}'
        return message


    # Deal with the 3 MOCs
    moc10 = read_moc(datadir, '10')
    moc50 = read_moc(datadir, '50')
    moc90 = read_moc(datadir, '90')
    mocimage = make_image(moc10, moc50, moc90)

    # get most probable point
#    skymap_filename = datadir + '/map.fits'
#    (raprob, deprob) = get_ra_dec(skymap_filename)
#    result['loc']['RA'] = raprob
#    result['loc']['Dec'] = deprob

    # Insert into database
    query = """
    INSERT INTO mma_events (
        event_tai, event_date, mocimage, 
        namespace, event_id, version, more_info,
        area10, area50, area90, active, params
    ) VALUES (
        %f, "%s", "%s",
        "%s", "%s", "%s","%s",
        %f, %f, %f, TRUE, '%s'
    ) """

    query = query % ( \
        event_tai, event_date, bytes2string(mocimage),  \
        namespace, event_id, version, result['more_info'], \
        area10, area50, area90, json.dumps(result['params']) \
    )

    cursor = database.cursor(buffered=True, dictionary=True)
    cursor.execute (query)
    last_mw_id = cursor.lastrowid
    cursor.close()
    database.commit()

    event = {'event_id': event_id,
            'event_tai': event_tai,
            'version'  : version,
            'mw_id'    : last_mw_id,
        }
    skymaphits = skymaps.get_skymap_hits(database, namespace, event, minmjd, maxmjd, verbose)
    nhits = len(skymaphits['diaObjectId'])
    if nhits > 0:
        skymaps.insert_skymap_hits(database, event, skymaphits)

    return ''

def get_ra_dec(skymap_filename):
    skymap = QTable.read(skymap_filename)
    i = np.argmax(skymap['PROBDENSITY'])
    uniq = skymap[i]['UNIQ']

    level, ipix = ah.uniq_to_level_ipix(uniq)
    nside = ah.level_to_nside(level)

    ra, dec = ah.healpix_to_lonlat(ipix, nside, order='nested')
    return (ra.deg, dec.deg)

def handle_event(database, namespace, dir, event_id, minmjd, maxmjd, verbose=False):
    nhits = 0
    ningested = 0
    for version in os.listdir(dir+'/'+event_id):
        # Only look at alerts whe havent seen before
        if not getDone(dir, event_id, version):
            # Set done flag so we dont come back
            setDone(dir, event_id, version)
            message = ''
#            try:
            if 1:
                message = insert_mma_alert(database, namespace, dir, event_id, version)
#            except Exception as e:
#                print('Error inserting mma alert in database' + str(e))

            # message says why it was rejected
            if len(message) == 0:
                ningested += 1
                print(event_id, version, 'ingested')
            else:
                print(event_id, version, 'not ingested:', message)

    return ningested

def mjd2date(mjd):
    date = datetime.strptime("1858/11/17", "%Y/%m/%d")
    date += timedelta(mjd)
    return date

def bytes2string(bytes):
    base64_bytes   = base64.b64encode(bytes)
    str = base64_bytes.decode('utf-8')
    return str

def string2bytes(str):
    base64_bytes  = str.encode('utf-8')
    bytes = base64.decodebytes(base64_bytes)
    return bytes

def read_moc(datadir, name):
    f = open(datadir + '/%s.moc' % name, 'rb')
    bytes = f.read()
    f.close()
    return bytes

def make_moc(mocbytes):
    inbuf = io.BytesIO(mocbytes)
    moc = MOC.from_fits(inbuf)
    return moc

def make_image(moc10, moc50, moc90):
    """ Makes an image of a skymap by laying down three mocs
        returning the resut as bytes that can be base64 encoded and put in the database
    """
    moc10 = make_moc(moc10)
    moc50 = make_moc(moc50)
    moc90 = make_moc(moc90)
    notmoc = moc10.complement()
    fig = plt.figure(figsize=(8, 5))
    with WCS(fig, fov=360 * u.deg, projection="AIT") as wcs:
        ax = fig.add_subplot(1, 1, 1, projection=wcs)
        notmoc.fill(ax=ax, wcs=wcs, alpha=1.0, fill=True, color="lightgray", linewidth=None)
        moc90.fill(ax=ax, wcs=wcs, alpha=1.0, fill=True, color="red",   linewidth=None)
        moc50.fill(ax=ax, wcs=wcs, alpha=1.0, fill=True, color="orange",linewidth=None)
        moc10.fill(ax=ax, wcs=wcs, alpha=1.0, fill=True, color="cyan",  linewidth=None)

    plt.grid(color="black", linestyle="dotted")
    outbuf = io.BytesIO()
    plt.savefig(outbuf, format='png', bbox_inches='tight', pad_inches=-0.85, dpi=200)
    plt.close()
    bytes = outbuf.getvalue()
    outbuf.close()
    return bytes

def getDone(dir, event_id, version):
    """ Return True if an empty file 'done' is found in event_id/version directory
    """
    flag = '%s/%s/%s/done' % (dir, event_id, version)
    return os.path.isfile(flag)

def setDone(dir, event_id, version):
    """ Create an empty file 'done' is found in event_id/version directory
    """
    flag = '%s/%s/%s/done' % (dir, event_id, version)
    datadir = '%s/%s/%s' % (dir, event_id, version)
    os.system('touch ' + flag) 

if __name__ == "__main__":
    """ Intended to run in a cron to harvest LVK alerts that appear in the directory
    """
    import sys
    from docopt import docopt
    args = docopt(__doc__)
#    print(args)

    if args['--maxmjd']: maxmjd = float(args['--maxmjd'])
    else:                maxmjd = skymaps.mjdnow()

    if args['--minmjd']: minmjd = float(args['--minmjd'])
    else:                minmjd = maxmjd - 30  # alerts from last month

    if args['--namespace']: namespace = args['--namespace']
    else:                   namespace = 'LVK'
    print('Using namespace', namespace)

    if namespace == 'LVK':
        import handle_LVK_yaml as handle_yaml
        dir = settings.MMA_DIRECTORY + '/LVK'
    elif namespace == 'ICC':
        import handle_ICC_yaml as handle_yaml
        dir = settings.MMA_DIRECTORY + '/ICC'
    elif namespace == 'ICGB':
        import handle_ICGB_yaml as handle_yaml
        dir = settings.MMA_DIRECTORY + '/ICGB'
    else:
        print('Unknown namespace ', namespace)
        sys.exit()

    database = db_connect.remote()

    verbose = True
    ningested = 0
    for file in sorted(os.listdir(dir)):
        event_id = file
        ningested += handle_event(database, namespace, dir, event_id, minmjd, maxmjd, verbose)
    print(ningested, 'event versions ingested')
