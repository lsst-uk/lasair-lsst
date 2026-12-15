"""
Annotation/tag test for Lasair using kafka.
Usage:
    ann_test.py <ann_topic>

Arguments:
    <ann_topic>     Annotation topic.

Options:
    -h --help    Show this help message.
"""

import sys
import time
import json
from lasair import lasair_client, lasair_consumer, LasairError
from docopt import docopt
from util import make_annotator, make_filter_ann, get_diaObjectId
from util import delete_annotator, delete_filter
sys.path.append('../../../common')
import settings
sys.path.append('../../../common/src')
import annotate_util

def get_banana(L, ann_topic):
    selected = f"objects.diaObjectId, JSON_EXTRACT({ann_topic}.classdict, '$.banana') AS banana"
    tables = f"objects, annotator:{ann_topic}"
    conditions = ""
    clist = L.query(selected, tables, conditions, limit=10)
    if len(clist) > 0:
        for c in clist:
            print(c)
        return int(c['banana'])
    else:
        return -99   # failed to find it

if __name__ == "__main__":
    args = docopt(__doc__)
    username = 'su'
    ann_topic = args['<ann_topic>']
    print(f'Using username {username} and annotator {ann_topic} ')

    if make_annotator(ann_topic, username) == 1:
        print('Cannot run test with existing annotator')
        sys.exit()

    diaObjectId = get_diaObjectId()

    endpoint = f"https://api.{settings.LASAIR_URL}/api"
    endpoint = f"https://{settings.LASAIR_URL}/api"
    print(f'using {endpoint}')
    L = lasair_client(settings.API_TOKEN, endpoint=endpoint)

    print("\nrunning with classdict")
    inserted_banana = 2
    classdict = {'banana':inserted_banana, 'mango':4}   # python dict
    ret = L.annotate( ann_topic, diaObjectId, 'apple',
        version='0.1', explanation='', 
        classdict=classdict, url='')
    print('sleep 60 to make sure the annotation has been processed')
    time.sleep(60)
    found_banana = get_banana(L, ann_topic)
    right1 = (found_banana == inserted_banana)

    print("\nrunning with string classdict")
    inserted_banana = 3
    classdict = '{"banana":%d, "mango":5}' % inserted_banana   # string of valid json
    ret = L.annotate( ann_topic, diaObjectId, 'pear',
        version='0.1', explanation='', 
        classdict=classdict, url='')
    print('sleep 60 to make sure the annotation has been processed')
    time.sleep(60)
    found_banana = get_banana(L, ann_topic)
    right2 = (found_banana == inserted_banana)

    classdict = '{"banana":2, "mango"=4}'   # string of bad json
    try:
        ret = L.annotate( ann_topic, diaObjectId, 'orange',
            version='0.1', explanation='', 
            classdict=classdict, url='')
        right3 = False
    except Exception as e:
        print("Bad JSON string", str(e))
        right3 = True

    # Finally clean up
    print('deleting annotator, annotations')
    delete_annotator(ann_topic)

    if right1 and right2 and right3:
        print('passed test')
        exit(0)
    else:
        print('failed test')
        exit(1)

