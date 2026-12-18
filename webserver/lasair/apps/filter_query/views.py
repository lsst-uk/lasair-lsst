import sys
sys.path.append('../common')
from src.topic_name import topic_name as topicName
from .utils import add_filter_query_metadata, run_filter, count_filter, check_query_zero_limit, delete_stream_file, topic_refresh
import random
from src import date_nid, db_connect, manage_status
from src.annotate_util import tag_topic
from lasair.apps.favourites.utils import marks_for_table, suppress_hidden
from django.shortcuts import render
from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q
from datetime import timezone
from lasair.apps.annotator.models import Annotators
from lasair.apps.watchmap.models import Watchmap
from lasair.apps.watchlist.models import Watchlist
from confluent_kafka import Producer, KafkaError, admin
from django.views.decorators.csrf import csrf_exempt
from lasair.apps.db_schema.utils import get_schema, get_schema_dict, get_schema_for_query_selected
from .models import filter_query
from .forms import filterQueryForm, UpdateFilterQueryForm, DuplicateFilterQueryForm
from lasair.query_builder import check_query, build_query, build_query_for_filter, FAVOURITE_ONLY, HIDDEN_INCLUDE
from django.conf import settings
import json
import re
import copy
import time
import datetime
from django.contrib import messages
import os
import sqlparse
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseRedirect
from django import forms


def set_filter_run_type(filterQuery, request):
    runOnAlert = request.POST.get('runOnAlert')
    runOnAnnotation = request.POST.get('runOnAnnotation')

    # THE IF-ELSE BELOW SETS THE 'run' FIELD TO 0, 1, 2 OR 3 DEPENDING ON WHETHER THE USER WANTS TO RUN THE FILTER ON NEW ALERTS AND/OR UPDATED ANNOTATIONS
    # runTypes = (
    #     (0, 'not active'),
    #     (1, 'on new alert'),
    #     (2, 'on updated annotation'),
    #     (3, 'both')
    # )
    if runOnAlert and runOnAnnotation:
        filterQuery.run = 3
    elif runOnAlert:
        filterQuery.run = 1
    elif runOnAnnotation:
        filterQuery.run = 2
    else:
        filterQuery.run = 0

    return filterQuery


@csrf_exempt
def filter_query_index(request):
    """*Return list of all filter queries viewable by user*

    **Key Arguments:**

    - `request` -- the original request

    **Usage:**

    ```python
    urlpatterns = [
        ...
        path('filters/', views.filter_query_index, name='filter_query_index'),
        ...
    ]
    ```
    """

    # PUBLIC FILTERS
    publicFilters = filter_query.objects.filter(public__gte=1).order_by('-output', 'name')
    publicFilters = add_filter_query_metadata(publicFilters, remove_duplicates=True)

    # USER FILTERS
    if request.user.is_authenticated:
        myFilters = filter_query.objects.filter(user=request.user).order_by('-output', 'name')
        myFilters = add_filter_query_metadata(myFilters)
    else:
        myFilters = None

    return render(request, 'filter_query/filter_query_index.html',
                  {'myFilters': myFilters,
                   'publicFilters': publicFilters,
                   'authenticated': request.user.is_authenticated})


def filter_query_detail(request, mq_id, action=False):
    """*return the result of a filter query*

    **Key Arguments:**

    - `request` -- the original request
    - `mq_id` -- the filter UUID
    - `run` -- run filter

    **Usage:**

    ```python
    urlpatterns = [
        ...
        path('filters/<int:mq_id>/', views.filter_query_detail, name='filter_query_detail'),
        ...
    ]
    ```
    """

    # CONNECT TO DATABASE AND GET FILTER
    msl = db_connect.readonly()
    cursor = msl.cursor(buffered=True, dictionary=True)
    filterQuery = get_object_or_404(filter_query, mq_id=mq_id)

    # IS USER ALLOWED TO SEE THIS RESOURCE?
    is_owner = (request.user.is_authenticated) and (request.user.id == filterQuery.user.id)
    is_public = (filterQuery.public > 0)
    is_visible = is_owner or is_public or request.user.is_superuser
    filterQuery.real_sql = build_query_for_filter(filterQuery, is_owner)
    if not is_visible:
        messages.error(request, "This filter is private and not visible to you")
        return render(request, 'error.html')

    if request.method == 'POST':
        form = UpdateFilterQueryForm(request.POST, instance=filterQuery, request=request)
        form.fields['runOnAlert'] = forms.BooleanField(required=False, initial=(filterQuery.run in [1, 3]))
        duplicateForm = DuplicateFilterQueryForm(request.POST, instance=filterQuery, request=request)
        action = request.POST.get('action')

    if request.method == 'POST' and is_owner and action == 'save':

        # UPDATING SETTINGS?
        if action == 'save' and form.is_valid():
            # UPDATING SETTINGS?
            filterQuery.name = request.POST.get('name')
            filterQuery.description = request.POST.get('description')

            filterQuery = set_filter_run_type(filterQuery, request)

            if request.POST.get('output'):
                filterQuery.output = int(request.POST.get('output'))
            else:
                filterQuery.output = 0

            if request.POST.get('public'):
                filterQuery.public = 1
            else:
                filterQuery.public = 0
            filterQuery.date_expire = \
                datetime.datetime.now(tz=timezone.utc) + datetime.timedelta(days=settings.ACTIVE_EXPIRE)

            # REFRESH STREAM
            tn = topicName(request.user.id, filterQuery.name)
            filterQuery.topic_name = tn
            delete_stream_file(request, filterQuery.name)
            message = ''
            if filterQuery.output is None:
                filterQuery.output = 0
            output = int(filterQuery.output)
            if output >= 2:
                try:
                    message = topic_refresh(filterQuery.real_sql, tn, output, limit=10)
                except Exception as e:
                    messages.error(request, f'The kafka topic could not be refreshed for this filter. {e}')
            filterQuery.save()
            if len(message) == 0:
                messages.success(request, f'Your filter has been successfully updated')
            else:
                messages.success(request, message)
    elif request.method == 'POST' and action == 'copy' and duplicateForm.is_valid():

        oldName = copy.deepcopy(filterQuery.name)
        name = request.POST.get('name')
        description = request.POST.get('description')
        newFil = filterQuery
        newFil.pk = None
        newFil.user = request.user
        newFil.name = request.POST.get('name')
        newFil.description = request.POST.get('description')
        newFil.output = request.POST.get('output')
        newFil.byte_query = settings.KAFKA_BYTE_QUOTA
        newFil.topic_name = tn = topicName(request.user.id, newFil.name)

        newFil = set_filter_run_type(newFil, request)

        if request.POST.get('public'):
            newFil.public = True
        else:
            newFil.public = False
        newFil.date_expire = \
            datetime.datetime.now() + datetime.timedelta(days=settings.ACTIVE_EXPIRE)
        # THE COPY BELONGS TO THE DUPLICATOR, SO ITS SQL MUST BE REBUILT FOR THEM
        newFil.real_sql = build_query_for_filter(newFil, is_owner=True)
        newFil.save()

        message = ''
        if newFil.output is None:
            newFil.output = 0
        filterQuery = newFil
        mq_id = filterQuery.pk

        message = ''
        if newFil.output:
            output = int(newFil.output)
        else:
            output = 0
        if output >= 2:
            try:
                message += topic_refresh(newFil.real_sql, tn, output, limit=10) + '<br/>'
            except Exception as e:
                messages.error(request, f'The kafka topic could not be refreshed for this filter. {e}')

        message += f'You have successfully copied the "{oldName}" filter  to My Filters.'
        messages.success(request, message)
        return redirect(f'filter_query_detail', mq_id)
    else:
        form = UpdateFilterQueryForm(instance=filterQuery, request=request)
        duplicateForm = DuplicateFilterQueryForm(instance=filterQuery, request=request)
        



    filterQuery = get_object_or_404(filter_query, mq_id=mq_id)

    is_owner = (request.user.is_authenticated) and (request.user.id == filterQuery.user.id)
    filterQuery.real_sql = build_query_for_filter(filterQuery, is_owner)
    # THE ACCORDION SHOWS THE SQL THAT ACTUALLY RUNS. ECHOING tables VERBATIM WOULD
    # PRINT 'favourite:only' AS IF IT WERE A TABLE AND WOULD HIDE A PREDICATE THAT
    # CHANGES THE RESULT SET; IT IS ALSO THE ONE PLACE A NON-OWNER CAN READ THAT A
    # PUBLIC FILTER IS RESTRICTED TO ITS OWNER'S FAVOURITES.
#    filterQuery.display_sql = sqlparse.format(
#        build_query_for_filter(filterQuery, is_owner, for_display=True),
#        reindent=True, keyword_case='upper', strip_comments=False)

    # This is the code that can go directly into the API query() method
    filterQuery.display_sql = f'selected = """{filterQuery.selected.strip()}"""\n'
    filterQuery.display_sql+= f'tables = "{filterQuery.tables.strip()}"\n'
    filterQuery.display_sql+= f'conditions = """{filterQuery.conditions.strip()}"""\n'

    # "SHOW ANYWAY" RE-RUNS THIS ONE PREVIEW WITHOUT THE EXCLUSION AND STORES NOTHING.
    # A LINK THAT REWROTE THE SAVED DEFINITION WOULD CHANGE WHAT THE PIPELINE EMITS TO
    # KAFKA AND TO THE DIGEST EVERY NIGHT; THE CHECKBOX IS THE DELIBERATE VERSION.
    show_hidden_now = request.user.is_authenticated and request.GET.get('show_hidden') == '1'

    # THE STANDING LINE, SHOWN ON EVERY FILTER PAGE RATHER THAN AS A ONE-OFF NOTICE:
    # THE PERSON WHO NEEDS TO READ IT IS THE ONE WHO HIDES THEIR FIRST OBJECT LATER
    tables_lower = (filterQuery.tables or '').lower()
    hidden_note = ''
    if request.user.is_authenticated and not show_hidden_now:
        if is_owner and HIDDEN_INCLUDE in tables_lower:
            hidden_note = 'Including your hidden objects'
        else:
            hidden_note = ''
    favourite_note = ''
    if FAVOURITE_ONLY in tables_lower:
        favourite_note = \
            f"Restricted to {filterQuery.user.username}'s favourited objects."

    cursor.execute(f'SELECT name, selected, tables, conditions, real_sql FROM myqueries WHERE mq_id={mq_id}')
    for row in cursor:
        query_name = row['name']
        selected = row['selected']
        tables = row['tables']
        conditions = row['conditions']
        real_sql = row['real_sql']
        filterQuery.real_sql = sqlparse.format(filterQuery.real_sql, reindent=True, keyword_case='upper', strip_comments=True)

    limit = 1000
    offset = 0
    count = None
    table = {}
    schema = {}

    hidden_omitted = 0

    if action == "run":
        table, schema, count, topic, error = run_filter(
            selected=filterQuery.selected,
            tables=filterQuery.tables,
            conditions=filterQuery.conditions,
            limit=limit,
            offset=offset,
            mq_id=mq_id,
            query_name=filterQuery.name,
            owner_topic=tag_topic(filterQuery.user.username),
            exclude_hidden=is_owner and not show_hidden_now)
        if error:
            messages.error(request, error)
        elif (is_owner and not show_hidden_now and count is not None and count < limit
                and HIDDEN_INCLUDE not in tables_lower):
            # ONE EXTRA COUNT, SO THE OWNER IS TOLD WHAT THE EXCLUSION REMOVED
            countWithHidden = count_filter(
                filterQuery.tables, filterQuery.conditions,
                owner_topic=tag_topic(filterQuery.user.username),
                exclude_hidden=False)
            if countWithHidden is not None and countWithHidden > count:
                hidden_omitted = countWithHidden - count

    # THE SQL EXCLUSION ABOVE IS SCOPED TO THE FILTER'S OWNER, BECAUSE IT IS THE
    # SAME SQL THE PIPELINE RUNS FOR KAFKA AND THE NIGHTLY DIGEST. A VIEWER WHO IS
    # NOT THE OWNER STILL EXPECTS THEIR OWN HIDDEN OBJECTS GONE, SO SUPPRESS THEM
    # HERE. FOR THE OWNER THIS IS A NO-OP: THE SQL ALREADY REMOVED THEM.
    suppress = not show_hidden_now and not (is_owner and HIDDEN_INCLUDE in tables_lower)
    if suppress:
        table, marks, suppressed = suppress_hidden(request.user, table)
        if suppressed:
            count = len(table)
            hidden_omitted = suppressed
    else:
        marks = marks_for_table(request.user, table)

    if count and count == limit:
        if settings.DEBUG:
            apiUrl = "https://lasair-lsst.readthedocs.io/en/develop/core_functions/rest-api.html"
        else:
            apiUrl = "https://lasair-lsst.readthedocs.io/en/main/core_functions/rest-api.html"
        messages.info(request, f"We are only displaying the first <b>{limit}</b> objects matched against this filter. But don't worry! You can access all results via the <a class='alert-link' href='{apiUrl}' target='_blank'>Lasair API</a>.")
    else:
        limit = False

    if "order by" in filterQuery.real_sql.lower():
        sortTable = False
    else:
        sortTable = True

    # info about kafka records produced and rejected
    if filterQuery.output and filterQuery.output >= 2:
        topic_name = filterQuery.topic_name
        ms = manage_status.manage_status(msl)
        nid = date_nid.nid_now()
        status = ms.read(nid)
        bp = int(status.get(topic_name+'_bytes_produced', 0))
        br = int(status.get(topic_name+'_bytes_rejected', 0))
        ap = int(status.get(topic_name+'_alerts_produced', 0))
        ar = int(status.get(topic_name+'_alerts_rejected', 0))
        kafka_message = f'Your kafka stream has produced {ap:,} alerts today ({bp:,} bytes of your quota of {filterQuery.byte_quota:,})'
        if ar > 0:
            kafka_message += f' and rejected {ar:,} alerts for being over quota'
    else:
        kafka_message = ''

    return render(request, 'filter_query/filter_query_detail.html', {
        'filterQ': filterQuery,
        'table': table,
        'marks': marks,
        'hidden_note': hidden_note,
        'favourite_note': favourite_note,
        'hidden_omitted': hidden_omitted,
        'show_hidden_now': show_hidden_now,
        'count': count,
        "schema": schema,
        "form": form,
        "duplicateForm": duplicateForm,
        'limit': str(limit),
        'sortTable': sortTable,
        'kafka_message': kafka_message,
    })

@login_required
def filter_query_create(request, mq_id=False):
    """*create or update a filter*

    **Key Arguments:**

    - `request` -- the original request
    - `mq_id` -- the fitler query ID (if updating an existing filter)

    **Usage:**

    ```python
    urlpatterns = [
        ...
        path('filters/create/', views.filter_query_create, name='filter_query_create'),
        path('filters/<int:mq_id>/update/', views.filter_query_create, name='filter_query_update')
        ...
    ]
    ```
    """
    message = ''

    # BUILD CONTENT FOR THE CREATION FORM
    schemas_core = {
        'objects': get_schema('objects', explodeSections=True),
        'objects_ext': get_schema('objects', extended=True, explodeSections=True),
        'crossmatch_tns': get_schema('crossmatch_tns', explodeSections=True),
        'sherlock_classifications': get_schema('sherlock_classifications', explodeSections=True),
        'mma_events': get_schema('mma_events', explodeSections=True),
        'mma_assoc': get_schema('mma_assoc', explodeSections=True),
    }
    schemas_addtional = {
        'watchlist_hits': get_schema('watchlist_hits', explodeSections=True),
        'annotations': get_schema('annotations', explodeSections=True),
    }

    filterQuery = None

    if request.method == 'POST' or mq_id:
        if request.method == 'POST':
            if mq_id:
                filterQuery = get_object_or_404(filter_query, mq_id=mq_id)
                form = filterQueryForm(request.POST, request=request, instance=filterQuery)
            else:
                form = filterQueryForm(request.POST, request=request)
            # COLLECT FORM CONTENT
            action = request.POST.get('action')
            selected = request.POST.get('selected')
            conditions = request.POST.get('conditions')
            watchlists = request.POST.get('watchlists')
            watchmaps = request.POST.getlist('watchmaps')
            annotators = request.POST.getlist('annotators')
            favouritesOnly = bool(request.POST.get('favouritesOnly'))
            includeHidden = bool(request.POST.get('includeHidden'))
            name = request.POST.get('name')
            description = request.POST.get('description')
            if request.POST.get('public'):
                public = 1
            else:
                public = 0
            run = request.POST.get('run')
            output = request.POST.get('output')

        elif request.method != 'POST' and mq_id:
            filterQuery = get_object_or_404(filter_query, mq_id=mq_id)
            form = filterQueryForm(request=request, instance=filterQuery)
            if filterQuery.user.id != request.user.id:
                messages.error(request, f'You cannot edit a filter you do not own.')
                return redirect(f'filter_query_detail', filterQuery.pk)

            # COLLECT FORM CONTENT
            action = False
            selected = form.fields['selected'].widget.attrs['value']
            conditions = form.fields['conditions'].widget.attrs['value']
            watchmaps, watchlists, annotators = None, None, None
            if "watchlists" in form.initial:
                watchlists = form.initial["watchlists"]
            if "watchmaps" in form.initial:
                watchmaps = form.initial["watchmaps"]
            if "annotators" in form.initial:
                annotators = form.initial["annotators"]
            favouritesOnly = form.initial.get("favouritesOnly", False)
            includeHidden = form.initial.get("includeHidden", False)

            name = form.fields['name'].widget.attrs.get('value')
            description = form.fields['description'].widget.attrs['value']
            public = form.initial["public"]
            run = form.initial["run"]
            output = form.initial["output"]

        # EXTRA DEFAULTS
        tables = "objects_ext"
        limit = 1000
        offset = 0

        # FIND THE TABLES THAT NEED TO BE QUIERIED FROM THE SELECT STATEMENT
        matchObjectList = re.findall(r'([a-zA-Z0-9_\-]*)\.([a-zA-Z0-9_\-]*)', selected)
        tables = [m[0] for m in matchObjectList]
        tables = (",").join(set(tables))
        if watchlists:
            tables += f", watchlist:{watchlists}"
        if watchmaps:
            watchmaps[:] = [str(w) for w in watchmaps]
            tables += f", area:{('&').join(watchmaps)}"

        if annotators:
            for a in annotators:
                tables = tables.replace(a + ",", "").replace(a, "")
            tables += f", annotator:{('&').join(annotators)}"
        if favouritesOnly:
            tables += f", {FAVOURITE_ONLY}"
        if includeHidden:
            tables += f", {HIDDEN_INCLUDE}"

        # RUN?
        if action and action.lower() == "run":

            table, tableSchema, nalert, topic, error = run_filter(
                selected=selected,
                tables=tables,
                conditions=conditions,
                limit=limit,
                offset=offset,
                mq_id=None,
                query_name=False,
                owner_topic=tag_topic(request.user.username))

            # SHOW THE ERROR THE SAME WAY THE SAVED-FILTER PAGE DOES
            if error:
                messages.error(request, error)

            # DISPLAY ONLY: NEVER SAVED OR EXECUTED. run_filter ABOVE ALREADY RAN
            # THE REAL QUERY WITH THE REAL MARK PREDICATES.
            display_sql = sqlparse.format(
                build_query(selected, tables, conditions,
                            owner_topic=tag_topic(request.user.username), for_display=True),
                reindent=True, keyword_case='upper', strip_comments=False)

            if "order by" in conditions.lower():
                sortTable = False
            else:
                sortTable = True

            return render(request, 'filter_query/filter_query_create.html', {'schemas_core': schemas_core, 'schemas_addtional': schemas_addtional, 'form': form, 'table': table, 'schema': tableSchema, 'limit': str(limit), 'display_sql': display_sql, "filterQ": filterQuery, 'sortTable': sortTable})

        # OR SAVE?
        elif action and action.lower() == "save" and len(name) and form.is_valid():

            sqlquery_real = sqlparse.format(
                build_query(selected, tables, conditions,
                            owner_topic=tag_topic(request.user.username)),
                reindent=True, keyword_case='upper', strip_comments=True)
            if filterQuery:
                filterQuery.name = name
                filterQuery.description = description
                if request.POST.get('run'):
                    filterQuery.run = int(request.POST.get('run'))
                else:
                    filterQuery.run = 0
                if request.POST.get('output'):
                    filterQuery.output = request.POST.get('output')
                    if filterQuery.output is None:
                        filterQuery.output = 0
                    else:
                        filterQuery.output = int(filterQuery.output)
                else:
                    filterQuery.output = 0

                if request.POST.get('public'):
                    filterQuery.public = 1
                else:
                    filterQuery.public = 0

                filterQuery = set_filter_run_type(filterQuery, request)
                filterQuery.selected = selected
                filterQuery.tables = tables
                filterQuery.conditions = conditions
                filterQuery.byte_quota = settings.KAFKA_BYTE_QUOTA
                filterQuery.real_sql = sqlquery_real
                # REFRESH STREAM
                tn = topicName(request.user.id, filterQuery.name)
                filterQuery.topic_name = tn
                delete_stream_file(request, filterQuery.name)
                verb = "updated"

            else:
                sqlquery_real = sqlparse.format(
                    build_query(selected, tables, conditions,
                                owner_topic=tag_topic(request.user.username)),
                    reindent=True, keyword_case='upper', strip_comments=True)
                tn = topicName(request.user.id, name)
                filterQuery = filter_query(user=request.user,
                                           name=name, description=description,
                                           public=public, run=run, output=output,
                                           byte_quota = settings.KAFKA_BYTE_QUOTA,
                                           selected=selected, conditions=conditions, tables=tables,
                                           real_sql=sqlquery_real, topic_name=tn)
                verb = "created"

            filterQuery.date_expire = \
                datetime.datetime.now() + datetime.timedelta(days=settings.ACTIVE_EXPIRE)
            filterQuery.save()
            message = ''

            # AFTER SAVING, DELETE THE TOPIC AND PUSH SOME RECORDS FROM THE DATABASE
            if filterQuery.output is None:
                filterQuery.output = 0
            output = int(filterQuery.output)
            if output >= 2:
                try:
                    message += topic_refresh(filterQuery.real_sql, tn, output, limit=10) + '<br/>'
                except Exception as e:
                    messages.error(request, f'The kafka topic could not be refreshed for this filter. {e}')

            filtername = form.cleaned_data.get('name')
            message += f'The "{filtername}" filter has been successfully {verb}'
            messages.success(request, message)
            return redirect(f'filter_query_detail', filterQuery.pk)

    else:
        form = filterQueryForm(request=request)

    return render(request, 'filter_query/filter_query_create.html', {'schemas_core': schemas_core, 'schemas_additional': schemas_addtional, 'form': form, 'limit': None})


def filter_query_log(request, topic):
    """*return the log file content for the filter*

    **Key Arguments:**

    - `request` -- the original request
    - `topic` -- the name of the filter topic

    **Usage:**

    ```python
    urlpatterns = [
        ...
        path('filters/log/<slug:topic>/', views.filter_query_log, name='filter_query_log'),
        ...
    ]
    ```
    """
    try:
        data = open(settings.BLOB_STORE_ROOT + '/streams/' + topic, 'r').read()
    except:
        messages.error(request, f'Cannot find log file for {topic}.')
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

    # GRAB TABLE FROM FILE
    table = json.loads(data)['digest']
    count = len(table)

    # GRAB MQ ID FROM FILENAME
    regex = re.compile(r'lasair_(\d*)')
    title = regex.sub("", topic, count=1)
    topicUserId = int(topic.replace('lasair_', '').replace(title, ''))
    filterQuery = filter_query.objects.filter(Q(topic_name=topic))
    if len(filterQuery):
        filterQuery = filterQuery[0]
    else:
        messages.error(request, f"Filter does not exist for topic '{topic}'.")
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

    # VERIFY USER ALLOWED TO VIEW
    if not filterQuery.public and filterQuery.user.id != request.user.id:
        messages.error(request, "This filter is private and not visible to you")
        return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

    form = UpdateFilterQueryForm(instance=filterQuery)

    tableSchema = get_schema_for_query_selected(filterQuery.selected)
    for k in table[0].keys():
        if k not in tableSchema:
            tableSchema[k] = "custom column"

    if "order by" in filterQuery.conditions.lower():
        sortTable = False
    else:
        sortTable = True

    return render(request, 'filter_query/filter_query_detail.html', {
        'filterQ': filterQuery,
        'table': table,
        'count': count,
        "schema": tableSchema,
        "form": form,
        'limit': None,
        'sortTable': sortTable
    })


@ login_required
def filter_query_delete(request, mq_id):
    """*delete a filter query*

    **Key Arguments:**

    - `request` -- the original request
    - `mq_id` -- the filter UUID

    **Usage:**

    ```python
    urlpatterns = [
        ...
        path('filters/<int:mq_id>/delete/', views.filter_query_delete, name='filter_query_delete'),
        ...
    ]
    ```
    """
    msl = db_connect.readonly()
    cursor = msl.cursor(buffered=True, dictionary=True)
    filterQuery = get_object_or_404(filter_query, mq_id=mq_id)
    name = filterQuery.name

    # DELETE FILTER
    if request.method == 'POST' and request.user.is_authenticated and filterQuery.user.id == request.user.id and request.POST.get('action') == "delete":
        filterQuery.delete()
        delete_stream_file(request, filterQuery.name)
        messages.success(request, f'The "{name}" filter has been successfully deleted')
    else:
        messages.error(request, f'You must be the owner to delete this filter')
    return redirect('filter_query_index')
