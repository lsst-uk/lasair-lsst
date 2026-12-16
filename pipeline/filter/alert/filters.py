import os, sys, time, json, datetime, smtplib
from confluent_kafka import Consumer, Producer, KafkaError
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dustmaps.sfd import SFDQuery
from astropy.coordinates import SkyCoord
from util import fetch_queries, dispose_query_results

import watchlists
import watchmaps
import mmagw

sys.path.append('../../common')
import settings
from src.send_email import send_email



def filters(fltr):
    try:
        query_list = fetch_queries(fltr)
    except Exception as e:
        fltr.log.error("ERROR: " + str(e))
        return None

    ntotal = run_queries(fltr, query_list)
    return ntotal


def run_queries(fltr, query_list):
    """
    Run all the queries (set to run on alert or both) against the local database
    """
    ntotal = 0
    for query in query_list:        # only run
        if query['run'] == settings.RUN_ALERT \
        or query['run'] == settings.RUN_BOTH:
            n = 0
            t = time.time()
            query_results = run_query(query, fltr.database_local)
            n += dispose_query_results(fltr, query, query_results)
            t = time.time() - t
            if n > 0:
                fltr.log.info('   %s(%d) got %d in %.1f seconds' % (query['topic_name'], query['output'], n, t))
                sys.stdout.flush()
            ntotal += n
    return ntotal


def run_query(query, msl):
    """run_query. Two cases here:

    Args:
        query:
        msl:
    """
    email = query['email']
    topic = query['topic_name']
    limit = settings.KAFKA_MAXALERTS    # filter can output a result for EVERY alert
    sqlquery_real = query['real_sql']

    # in any case, 10 second timeout and limit the output
    sqlquery_real = ('SET STATEMENT max_statement_time=%d FOR %s LIMIT %d' %
                     (settings.MAX_STATEMENT_TIME, sqlquery_real, limit))

    cursor = msl.cursor(buffered=True, dictionary=True)
    n = 0
    query_results = []
    utc = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M:%S")
    try:
        cursor.execute(sqlquery_real)
        for record in cursor:
            recorddict = dict(record)
            recorddict['UTC'] = utc
            query_results.append(recorddict)
            n += 1
    except Exception as e:
        error = ("%s UTC: Your streaming query %s didn't run, the error is: %s, please check it,"
                 "and write to lasair-help@mlist.is.ed.ac.uk if you want help." % (utc, topic, str(e)))
        print(error)
        print(sqlquery_real)
        send_email(email, topic, error)
        return []

    return query_results

