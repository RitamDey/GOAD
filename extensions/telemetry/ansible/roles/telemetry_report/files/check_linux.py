"""Check the state of the logs on a linux host, does not modify anything. Parameter : the wanted settings in json."""
import json
import os
import subprocess
import sys

conf = json.loads(sys.argv[1])
checks = []


def run(command):
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return result.returncode, result.stdout


def check(name, function):
    """function returns (ok, detail)"""
    try:
        ok, detail = function()
    except Exception as error:
        ok, detail = False, str(error)
    checks.append({'name': name, 'ok': bool(ok), 'detail': detail})


def auditd():
    state = dict(line.split()[:2] for line in run(['auditctl', '-s'])[1].splitlines() if len(line.split()) > 1)
    rules = run(['auditctl', '-l'])[1]
    problems = []
    if state.get('enabled') not in ('1', '2') or state.get('pid', '0') == '0':
        problems.append('auditd is not started')
    if 'goad_' not in rules or 'process_creation' not in rules:
        problems.append('the rules of the extension are not loaded')
    if not os.path.exists('/var/log/audit/audit.log'):
        problems.append('no file /var/log/audit/audit.log')
    # lost : events not logged since the start of the computer, because there were too many of them
    return not problems, ', '.join(problems + [f"{len(rules.splitlines())} rules, {state.get('lost', '?')} events lost"])


def system_logs():
    missing = [path for path in ('/var/log/auth.log', '/var/log/syslog') if not os.path.exists(path)]
    return not missing, f"missing : {', '.join(missing)}" if missing else 'auth.log, syslog'


def journal():
    return os.path.isdir('/var/log/journal'), 'kept after a restart' if os.path.isdir('/var/log/journal') else 'no folder /var/log/journal'


def ssh():
    level = [line.split()[1] for line in run(['sshd', '-T'])[1].splitlines() if line.startswith('loglevel ')]
    return level == [conf['ssh_log_level'].upper()], f"log level {level[0] if level else 'unknown'}"


def sysmon():
    state = run(['systemctl', 'is-active', 'sysmon'])[1].strip()
    return state == 'active', state


if conf['auditd']:
    check('auditd', auditd)
if conf['logs']:
    check('system logs', system_logs)
    check('journal', journal)
    check('ssh', ssh)
if conf['sysmon']:
    check('sysmon', sysmon)
print(json.dumps(checks))
