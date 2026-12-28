#!/usr/bin/env python3
"""Measure the resources used by the elk vm, one csv line per minute.

Launch it on the elk vm for each phase (idle, normal use, attacks...) :
    sudo python3 benchmark.py idle 30 >> benchmark.csv

mem_available_mb : memory still available on the vm        swap_mb       : must stay near 0
es_mb, kibana_mb : resident memory of the processes        es_heap_pct   : elasticsearch heap used
events_min       : events received since the last line      disk_mb       : size of the winlogbeat indices
lag_p50, lag_p95 : seconds between the creation of an event on windows and its indexing
rejected         : write requests refused by elasticsearch since its start, must stay at 0
"""
import base64
import json
import ssl
import subprocess
import sys
import time
import urllib.request

SECRET = '/etc/goad-elk/elastic'
CA = '/etc/elasticsearch/certs/http_ca.crt'
COLUMNS = ['time', 'phase', 'mem_available_mb', 'swap_mb', 'es_mb', 'es_heap_pct', 'kibana_mb',
           'events_min', 'disk_mb', 'lag_p50', 'lag_p95', 'rejected']

context = ssl.create_default_context(cafile=CA)
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))
auth = base64.b64encode(b'elastic:' + open(SECRET, 'rb').read().strip()).decode()


def es(path, body=None):
    request = urllib.request.Request('https://localhost:9200' + path, json.dumps(body).encode() if body else None,
                                     {'Authorization': 'Basic ' + auth, 'Content-Type': 'application/json'})
    with opener.open(request, timeout=30) as response:
        return json.load(response)


def meminfo():
    return {line.split(':')[0]: int(line.split()[1]) // 1024 for line in open('/proc/meminfo')}


def rss(user):
    """memory of the processes of a user, elasticsearch and kibana have their own"""
    result = subprocess.run(['ps', '-u', user, '-o', 'rss='], capture_output=True, text=True)
    return sum(map(int, result.stdout.split())) // 1024


def count():
    return es('/winlogbeat-*/_count')['count']


def lag():
    result = es('/winlogbeat-*/_search', {
        'size': 0,
        'query': {'range': {'event.ingested': {'gte': 'now-1m'}}},
        'runtime_mappings': {'lag': {'type': 'double', 'script': {
            'source': "if (doc['event.ingested'].size() > 0) "
                      "emit((doc['event.ingested'].value.toInstant().toEpochMilli() "
                      "- doc['@timestamp'].value.toInstant().toEpochMilli()) / 1000.0)"}}},
        'aggs': {'lag': {'percentiles': {'field': 'lag', 'percents': [50, 95]}}}})
    values = result['aggregations']['lag']['values']
    return ['' if values[p] is None else round(values[p], 1) for p in ('50.0', '95.0')]


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    phase, minutes = sys.argv[1], int(sys.argv[2])
    if sys.stdout.seekable() and sys.stdout.tell() == 0 or sys.stdout.isatty():
        print(','.join(COLUMNS), flush=True)
    previous = count()
    for _ in range(minutes):
        time.sleep(60)
        memory, current = meminfo(), count()
        node = next(iter(es('/_nodes/stats/jvm,thread_pool')['nodes'].values()))
        disk = es('/winlogbeat-*/_stats/store')['_all']['total']['store']['size_in_bytes'] // 2 ** 20
        line = [time.strftime('%Y-%m-%dT%H:%M:%S'), phase, memory['MemAvailable'],
                memory['SwapTotal'] - memory['SwapFree'], rss('elasticsearch'), node['jvm']['mem']['heap_used_percent'],
                rss('kibana'), current - previous, disk, *lag(), node['thread_pool']['write']['rejected']]
        print(','.join(map(str, line)), flush=True)
        previous = current


if __name__ == '__main__':
    main()
