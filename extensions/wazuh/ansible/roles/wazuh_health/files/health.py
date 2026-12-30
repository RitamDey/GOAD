#!/usr/bin/env python3
"""Check the wazuh installation, does not modify anything. The parameters are read in json on the standard input.

An error (exit code 1) is something broken : service, connection, missing agent...
"not observed yet" is not an error : the source is configured but its computer did not create any event for it in the last 24 hours.
"""
import base64
import json
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request

conf = json.load(sys.stdin)
errors = []
context = ssl._create_unverified_context()   # only local addresses
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))


def request(url, user=None, password=None, token=None, body=None, method=None):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    elif user:
        headers['Authorization'] = 'Basic ' + base64.b64encode(f'{user}:{password}'.encode()).decode()
    data = json.dumps(body).encode() if body is not None else None
    with opener.open(urllib.request.Request(url, data, headers, method=method), timeout=20) as response:
        return response.status, response.read()


def indexer(path, body=None):
    return json.loads(request(conf['indexer_url'] + path, 'admin', conf['dashboard_password'], body=body)[1])


def run(*command):
    result = subprocess.run(command, capture_output=True, text=True)
    return result.returncode, result.stdout + result.stderr


def check(name, function, fix):
    """function returns (ok, detail)"""
    try:
        ok, detail = function()
    except urllib.error.HTTPError as error:
        ok, detail = False, f'http error {error.code}'
    except Exception as error:
        ok, detail = False, str(error)
    print(f"  {'OK   ' if ok else 'ERROR'} {name}{' : ' + detail if detail else ''}")
    if not ok:
        errors.append(f'{name} : {detail} --> {fix}')
    return ok


def service(name, package):
    state = run('systemctl', 'is-active', name)[1].strip()
    version = run('dpkg-query', '-W', '-f=${Version}', package)[1]
    ok = state == 'active' and (package == 'filebeat' or version.split('-')[0] == conf['version'])
    return ok, f'{state}, version {version}'


def cluster():
    status = indexer('/_cluster/health')['status']
    return status != 'red', f'cluster {status}'


def retention():
    names = 'wazuh-alerts-*,wazuh-archives-*'
    indices = [i for i in indexer(f'/_plugins/_ism/explain/{names}').items() if isinstance(i[1], dict)]
    without = [name for name, value in indices if not value.get('policy_id') and
               not value.get('index.plugins.index_state_management.policy_id')]
    return not without, f"no retention on {', '.join(without)}" if without else f"{len(indices)} indices, deleted after {conf['retention_days']} days"


def filebeat():
    code, output = run('filebeat', 'test', 'output')
    return code == 0, '' if code == 0 else output.strip().splitlines()[-1].strip()


def ruleset():
    code, output = run('/var/ossec/bin/wazuh-analysisd', '-t')
    try:
        version = open('/var/ossec/etc/goad_socfortress.version').read().split()[0][:7]
    except OSError:
        return False, 'the SOCFortress rules are not installed'
    return code == 0, f'SOCFortress {version}' if code == 0 else output.strip().splitlines()[-1]


def api():
    global token
    token = json.loads(request(conf['api_url'] + '/security/user/authenticate', 'wazuh', conf['api_password'], method='POST')[1])['data']['token']
    return True, 'login ok'


def api_get(path):
    return json.loads(request(conf['api_url'] + path, token=token)[1])['data']


def dashboard():
    status = request('https://127.0.0.1/app/login')[0]
    return status == 200, ''


def find_agents():
    agents = api_get('/agents?limit=500&select=id,name,ip,registerIP,status,version')['affected_items']
    return {address: agent for agent in agents if agent['id'] != '000' for address in (agent.get('registerIP'), agent.get('ip')) if address}


def capabilities(agent_id):
    """state of the modules of an agent, they need some minutes after the first start"""
    result = []
    for name, path, test in (
            ('inventory', f'/syscollector/{agent_id}/os', lambda d: d['total_affected_items'] > 0),
            ('SCA', f'/sca/{agent_id}', lambda d: d['total_affected_items'] > 0),
            ('FIM', f'/syscheck/{agent_id}/last_scan', lambda d: bool(d['affected_items'] and d['affected_items'][0].get('end')))):
        try:
            result.append(f"{name} {'ok' if test(api_get(path)) else 'not yet'}")
        except Exception:
            result.append(f'{name} not yet')
    return ', '.join(result)


def observed():
    """{agent id : {source : number of events}} of the last 24 hours"""
    index = 'wazuh-archives-*' if conf['archives'] else 'wazuh-alerts-*'
    result = indexer(f'/{index}/_search?ignore_unavailable=true', {
        'size': 0, 'query': {'range': {'timestamp': {'gte': 'now-24h'}}},
        'aggs': {'agents': {'terms': {'field': 'agent.id', 'size': 500}, 'aggs': {
            'channels': {'terms': {'field': 'data.win.system.channel', 'size': 50}},
            'locations': {'terms': {'field': 'location', 'size': 50}}}}}})
    sources = {}
    for agent in result.get('aggregations', {}).get('agents', {}).get('buckets', []):
        sources[agent['key']] = {b['key']: b['doc_count'] for name in ('channels', 'locations') for b in agent[name]['buckets']}
    return sources


print('Central services')
provision = 'launch provision_extension wazuh'
for name, package in (('wazuh-indexer', 'wazuh-indexer'), ('wazuh-manager', 'wazuh-manager'), ('filebeat', 'filebeat'), ('wazuh-dashboard', 'wazuh-dashboard')):
    check(f'service {name}', lambda: service(name, package), f'journalctl -u {name}, then {provision}')
check('indexer', cluster, 'see /var/log/wazuh-indexer/wazuh-cluster.log')
check('retention', retention, provision)
check('manager to indexer (filebeat)', filebeat, provision)
check('dashboard', dashboard, 'journalctl -u wazuh-dashboard')
check('rules', ruleset, provision)
api_ok = check('api of the manager', api, provision)

if api_ok:
    print('Agents')
    deadline = time.time() + conf['wait_agents']
    while True:
        agents = find_agents()
        waiting = [e for e in conf['expected'] if agents.get(e['ip'], {}).get('status') != 'active']
        if not waiting or time.time() > deadline:
            break
        time.sleep(5)
    events = observed()
    for expected in conf['expected']:
        agent = agents.get(expected['ip'])
        name = f"{expected['name']} ({expected['ip']})"
        if agent is None:
            check(name, lambda: (False, 'not registered'), 'check the agent service on this computer and its access to the ports 1514 and 1515 of the wazuh vm')
            continue
        version = agent.get('version', '').replace('Wazuh v', '')
        ok = check(name, lambda: (agent['status'] == 'active' and version == conf['version'], f"{agent['name']}, {agent['status']}, version {version or 'unknown'}"),
                   'start the agent service on this computer' if version == conf['version'] else provision)
        if ok:
            print(f"          {capabilities(agent['id'])}")
        seen = events.get(agent['id'], {})
        for source in conf['sources'][expected['os']]:
            number = sum(seen.get(name, 0) for name in source.split(' or '))
            print(f"          {source} : {str(number) + ' events in 24h' if number else 'not observed yet'}")

print(f"{len(errors)} error(s)")
for error in errors:
    print(f'- {error}')
sys.exit(1 if errors else 0)
