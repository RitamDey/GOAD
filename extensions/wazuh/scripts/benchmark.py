#!/usr/bin/env python3
"""Measure the resources used by the wazuh vm, one csv line per minute.

Copy it on the wazuh vm and launch it for each phase (idle, normal use, attacks...) :
    sudo python3 benchmark.py <dashboard password> idle 30 >> benchmark.csv

mem_available_mb : memory still available on the vm      swap_mb    : must stay near 0
*_mb             : resident memory of each service       heap_pct   : indexer heap used
events_min       : events received since the last line    alerts_min : alerts created since the last line
indices_mb       : size of the wazuh indices             logs_mb    : size of the log files of the manager
delay_s          : seconds between the creation of a test event on the vm and the moment it can be found (empty : more than 45s)
dropped          : events dropped by the manager since its start, must stay at 0
"""
import base64
import json
import re
import ssl
import subprocess
import sys
import time
import urllib.request

COLUMNS = ['time', 'phase', 'mem_available_mb', 'swap_mb', 'indexer_mb', 'heap_pct', 'manager_mb', 'dashboard_mb', 'filebeat_mb',
           'events_min', 'alerts_min', 'indices_mb', 'logs_mb', 'disk_free_gb', 'delay_s', 'dropped']

context = ssl.create_default_context(cafile='/etc/wazuh-indexer/certs/root-ca.pem')
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))


def indexer(path, body=None):
    request = urllib.request.Request('https://127.0.0.1:9200' + path, json.dumps(body).encode() if body else None,
                                     {'Authorization': 'Basic ' + auth, 'Content-Type': 'application/json'})
    with opener.open(request, timeout=30) as response:
        return json.load(response)


def run(command):
    return subprocess.run(command, shell=True, capture_output=True, text=True).stdout.split()


def rss(selection):
    return sum(map(int, run(f'ps {selection} -o rss='))) // 1024


def meminfo():
    return {line.split(':')[0]: int(line.split()[1]) // 1024 for line in open('/proc/meminfo')}


def count(index):
    return indexer(f'/{index}/_count?ignore_unavailable=true')['count']


def delay():
    marker = f'goadbenchmark{time.time_ns()}'
    start = time.time()
    subprocess.run(['logger', marker], check=True)
    while time.time() - start < 45:
        if indexer('/wazuh-archives-*/_search?ignore_unavailable=true', {
                'size': 0, 'query': {'match': {'full_log': marker}}})['hits']['total']['value']:
            return round(time.time() - start, 1)
        time.sleep(0.5)
    return ''


def dropped():
    try:
        state = open('/var/ossec/var/run/wazuh-analysisd.state').read()
        return re.search(r"events_dropped='(\d+)'", state).group(1)
    except (OSError, AttributeError):
        return ''


def main():
    global auth
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    auth = base64.b64encode(('admin:' + sys.argv[1]).encode()).decode()
    phase, minutes = sys.argv[2], int(sys.argv[3])
    if sys.stdout.isatty() or (sys.stdout.seekable() and sys.stdout.tell() == 0):
        print(','.join(COLUMNS), flush=True)
    events, alerts = count('wazuh-archives-*'), count('wazuh-alerts-*')
    for _ in range(minutes):
        time.sleep(60 - time.time() % 60)
        memory, new_events, new_alerts = meminfo(), count('wazuh-archives-*'), count('wazuh-alerts-*')
        node = next(iter(indexer('/_nodes/stats/jvm')['nodes'].values()))
        size = indexer('/wazuh-*/_stats/store')['_all']['total']['store']['size_in_bytes'] // 2 ** 20
        line = [time.strftime('%Y-%m-%dT%H:%M:%S'), phase, memory['MemAvailable'], memory['SwapTotal'] - memory['SwapFree'],
                rss('-u wazuh-indexer'), node['jvm']['mem']['heap_used_percent'],
                sum(map(int, run("ps -eo rss=,args= | grep '[/]var/ossec' | awk '{print $1}'"))) // 1024,
                rss('-u wazuh-dashboard'), rss('-C filebeat'), new_events - events, new_alerts - alerts, size,
                run('du -sm /var/ossec/logs')[0], run('df --output=avail --block-size=1G /var')[1], delay(), dropped()]
        print(','.join(map(str, line)), flush=True)
        events, alerts = new_events, new_alerts


if __name__ == '__main__':
    main()
