# wazuh

!!! success "Thanks!"
    Credits and huge thanks to [aleemladha](https://github.com/aleemladha) for the ansible role. [https://github.com/Orange-Cyberdefense/GOAD/pull/215](https://github.com/Orange-Cyberdefense/GOAD/pull/215)

- Extension name : `wazuh`
- Description : Add a wazuh 4.14.12 server and an agent on all the domain computers + SOCFortress rules (https://github.com/socfortress/Wazuh-Rules)
- Compatibility  : *
- Providers : virtualbox/azure/vmware/aws/ludus
- Add a machine  : wazuh (ip_range.51)

!!! info
    This is a lab to learn detection, not a production installation. Wazuh collects events, creates alerts and has some response actions, it
    does not replace a commercial EDR.

!!! warning "impacts"
    - add a wazuh machine (8GB of ram)
    - add a wazuh agent on all the windows computers, and on the linux computers of the domain
    - change the local audit policy and the powershell logs of the windows computers. No GPO is added or modified
    - install auditd on the linux computers

## Prerequisites

- On ludus prepare template :
```
ludus templates add -d ubuntu-22.04-x64-server
ludus templates build
```

- A lab installed
- 20GB free on the disk of the wazuh machine for the first start (it unpacks its vulnerability database, then it uses 12GB)
- An internet access for the wazuh machine and the computers of the lab during the installation

!!! warning "ram"
    GOAD uses 20GB of ram and this machine 8GB. With the elk extension (4GB) nothing is left on a computer with 32GB, choose one of them.

## Installation

- select your instance
```
load <instance_id>
```

- install the wazuh extension
```
install_extension wazuh
```

- The installation ends with a report, see [Report](#report)
- `provision_extension wazuh` can be launched again at any time : it repairs a stopped agent or a changed password, and upgrades the old agents

### Upgrade from an old version of the extension (wazuh 4.8)

The agents are upgraded but not the server. If the server has another version the installation stops with a message : destroy the wazuh
machine (the collected events are lost) and launch `install_extension wazuh` again.

## Access

| | Address | User | Password |
|---|---|---|---|
| Dashboard | https://{{ip_range}}.51 | `admin` | `SuperSecure67?` |
| API | https://{{ip_range}}.51:55000 | `wazuh` | `SuperSecure67?` |

- Example with the default ip range : https://192.168.56.51
- The certificate is self-signed, accept the warning of your browser
- These passwords are public, only for the lab. They are in `extensions/wazuh/vars/lab_credentials.yml` : to change them modify this file and launch `provision_extension wazuh`. Wazuh only accepts passwords of 8 to 64 characters with an upper case letter, a lower case letter, a number and one of these symbols : `. * + ? -`

| Port of the wazuh machine | Used by |
|---|---|
| 443 | dashboard |
| 1514, 1515 | agents : events, registration |
| 55000 | API |
| 9200 | indexer, only on the wazuh machine (127.0.0.1) |

## Search the events

- Alerts : `Threat intelligence > Threat Hunting`, or `Explore > Discover` with the `wazuh-alerts-*` index pattern
- All the events, also without alert : `Explore > Discover` with the `wazuh-archives-*` index pattern. Useful to write new rules

## Collected events

| Computers | Source | Used for |
|---|---|---|
| windows | Security, System, Application | logons, kerberos, accounts, active directory changes, services |
| windows | Microsoft-Windows-PowerShell/Operational, Windows PowerShell | commands and content of the scripts |
| windows | Microsoft-Windows-WMI-Activity/Operational (5857 to 5861) | remote execution and persistence with wmi |
| windows | Microsoft-Windows-Windows Defender/Operational | detections of the antivirus |
| windows | Microsoft-Windows-Sysmon/Operational | processes, network, access to lsass... **only if sysmon is installed** |
| linux | journald | logons, sudo, services |
| linux | /var/log/audit/audit.log | commands executed by the users |

Wazuh also checks on each computer : the integrity of the files (FIM), the configuration (SCA), the inventory and the vulnerabilities. The active
responses are available but nothing is blocked by default.

Known limits :

- **Sysmon is not installed by this extension.** Without it most of the rules of the `Windows_Sysmon` and `Endpoint Threats` packs do not create alerts. The agents collect its events if you install it, with the elk extension for example
- By default the agent does not send some very frequent events of the Security log (5145, 5156, 4656, 4658, 4663...)
- DCSync (4662) needs an audit rule (SACL) on the root of the domain. To check it, or to add it with `-Apply`, launch [dc_audit_policy.ps1](https://github.com/socfortress/Wazuh-Rules/blob/rules-790/Active%20Directory%20Attacks/dc_audit_policy.ps1) on the domain controllers
- No alert does not mean that the attack was not possible : the event must be created, collected, and known by a rule

### Reduce the number of events

| Setting (`globalsettings.ini`) | Effect |
|---|---|
| `wazuh_archive_all_events=false` | keep only the alerts |
| `windows_audit_powershell_module_logging=false` | no 4103 events |
| `wazuh_linux_audit=false` | no auditd on linux |

The list of the event logs is in `extensions/wazuh/ansible/roles/wazuh_common/defaults/main.yml`.

## SOCFortress rules

- Version : [rules-790](https://github.com/socfortress/Wazuh-Rules/releases/tag/rules-790) (commit 79cdc6d). The commit is checked during the installation
- Installed packs : Active Directory Attacks (kerberoasting, asreproast, dcsync), Windows_Sysmon, Sysmon New Events, Windows Powershell, Windows Sigma Rules, Endpoint Threats, Exclusion Rules
- The other packs are for products that are not in the lab (cloud, firewalls, EDR...). `Auditd` is not installed because it replaces the default rules of wazuh
- Your own rules : add them in new files in `/var/ossec/etc/rules`, they are never modified. The installation stops if one of your files has the same name as a SOCFortress file
- To change the packs or the version modify `wazuh_socfortress_packs`, `wazuh_socfortress_release` and `wazuh_socfortress_commit`, then launch `provision_extension wazuh`
- If the manager refuses the new rules the previous ones are restored automatically

## Report

At the end of the installation, or with `--tags health` :
```bash
cd extensions/wazuh/ansible
ansible-playbook -i ../../../ad/<lab>/data/inventory -i ../../../workspace/<instance_id>/inventory -i ../../../workspace/<instance_id>/wazuh_inventory -i ../../../globalsettings.ini install.yml --tags health
```

- `ERROR` : something does not work, the last lines explain how to fix it
- `not observed yet` : not an error, the source is configured but no event was received from it in the last 24 hours
- `not yet` : the first scan of this module is not finished, it needs some minutes

## Disk and memory

- The indices and the log files of the manager are deleted after 7 days (`wazuh_retention_days`). This limits the age of the events, not the total size
- The 8GB of ram are the value recommended by wazuh, not measured in a full lab. To measure it copy `extensions/wazuh/scripts/benchmark.py` on the wazuh machine :
```bash
sudo python3 benchmark.py 'SuperSecure67?' idle 30 >> benchmark.csv
sudo python3 benchmark.py 'SuperSecure67?' attacks 60 >> benchmark.csv
```

## Troubleshooting

- Agent `not registered` or `disconnected` : on windows look at `C:\Program Files (x86)\ossec-agent\ossec.log`, on linux at `/var/ossec/logs/ossec.log`
- Installation of the server : `/var/log/wazuh-install.log`
- Rules : `sudo /var/ossec/bin/wazuh-analysisd -t` and `/var/ossec/logs/ossec.log`

## credits

- https://github.com/aleemladha (https://github.com/Orange-Cyberdefense/GOAD/pull/215)
- https://github.com/socfortress/Wazuh-Rules
