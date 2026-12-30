# elk

- Extension name : `elk`
- Compatibility  : `*`
- Providers : virtualbox/azure/vmware/aws/ludus
- Add a machine  : elk  (ip_range.50)

- Install elasticsearch and kibana 9.6 on the elk machine
- Install sysmon and winlogbeat on all the windows domain computers, winlogbeat sends the events directly to elasticsearch
- Enable the windows audit policy and the powershell logs needed to create the interesting events
- Infos : log encyclopedia : https://www.ultimatewindowssecurity.com/securitylog/encyclopedia/

!!! info
    Sysmon and winlogbeat collect events, this is not an EDR : nothing is blocked and there is no response action.

!!! warning "impacts"
    - add a linux machine
    - add sysmon and winlogbeat on all the windows computers
    - change the local audit policy and the powershell logs of all the windows computers. No GPO is added or modified.

## prerequisites

- You need `sshpass` for the elk installation
```bash
sudo apt install sshpass
```

- On ludus prepare template :
```
ludus templates add -d ubuntu-22.04-x64-server
ludus templates build
```

- The elk machine and the windows computers need an internet access during the installation

## Install

- select your instance
```
load <instance_id>
```

- install the elk extension
```
install_extension elk
```

The installation ends with a check of each windows computer : a test event is created in each event log and must be received by elasticsearch.

### Upgrade from an old version of the extension (elasticsearch 7)

Elasticsearch 7 can not be upgraded to this version. If the elk machine was installed with an old version of the extension the
installation stops with a message : destroy the elk machine (the collected logs are lost) and launch `install_extension elk` again.
The windows computers are upgraded without any manual action.

## Access

- Kibana : https://{{ip_range}}.50:5601 (example with the default ip range : https://192.168.56.50:5601)
- The certificate is self-signed, accept the warning of your browser
- User : `elastic`
- Password : `SuperSecure67!`
- To read the events open `Analytics > Discover` and select the `winlogbeat-*` data view
- On aws and azure the elk machine is only reachable from the lab network, use `ssh_jumpbox_proxy <proxy_port>` in the goad console and set it as socks proxy in your browser

### Change the password

- The default password is public, change it if other people can reach the lab network. Add this on a new line at the end of the `globalsettings.ini` file, before or after the installation (6 characters minimum) :
```ini
elk_elastic_password=MyPassword
```
- then launch :
```
provision_extension elk
```
- If the password does not work anymore launch `provision_extension elk` : it is set again
- The passwords used between the services (kibana, winlogbeat) are random, they are generated on the elk machine in `/etc/goad-elk`

## Architecture

```
windows computers                                        elk machine
sysmon + audit policy --> event logs --> winlogbeat --https--> elasticsearch:9200 <--https-- kibana:5601
```

- There is no logstash, the ingest pipelines of elasticsearch convert the events to the Elastic Common Schema (ECS)
- Winlogbeat uses the `goad_winlogbeat` user, it can only add events : it can not read, modify or delete the logs
- Ports 9200 and 5601 are open on the lab network. All the connections use tls and need an account

| Version | Value |
|---|---|
| elasticsearch, kibana, winlogbeat | 9.6.0 (`elk_version`), maintained until october 2027 or later. 8.19 is only maintained until january 2027 |
| sysmon | 15.21, the last version for windows server 2016 (15.22 and later need windows server 2019) |
| sysmon configuration | [SwiftOnSecurity](https://github.com/SwiftOnSecurity/sysmon-config) (commit edd7376) with some changes for GOAD, search `GOAD` in the file |

!!! info "sysmon download"
    Microsoft only offers the last version of sysmon to download, so the copy of the microsoft file saved by
    [archive.org](https://web.archive.org/web/20260624065118/https://download.sysinternals.com/files/Sysmon.zip) is used. Its sha256 is
    checked before the installation.

    Archive.org is a free service run by a non-profit : the file is downloaded only one time on the computer running goad, kept in
    `extensions/elk/ansible/roles/logs_windows/files/` and used for all the hosts and all your labs. Do not delete it if you install your labs
    again. If the download fails the error message explains how to add the file manually.

    To use another version set `sysmon_zip_url` and `sysmon_zip_sha256` in `globalsettings.ini`.

## Collected events

| Event log | Events | Used for | Created by |
|---|---|---|---|
| Microsoft-Windows-Sysmon/Operational | all | process, network, registry, dns, access to lsass (10), pipes of attack tools (17, 18) | sysmon |
| Security | all | logons, kerberos (4768, 4769), ntlm (4776), accounts and groups, active directory changes (4662, 5136), process (4688) | audit policy |
| System | all | new services (7045) | windows |
| Application | all | mssql and other applications | windows |
| Windows PowerShell | 400, 403, 600, 800 | start of powershell, use of the version 2 | windows |
| Microsoft-Windows-PowerShell/Operational | 4103, 4104, 4105, 4106 | commands and content of the scripts | powershell logs |
| Microsoft-Windows-WMI-Activity/Operational | 5857 to 5861 | remote execution and persistence with wmi | windows |

Known limits :

- 4662 and 5136 are only created for the active directory objects with an audit rule (SACL). The extension does not add any
- 4886 and 4887 (adcs) also need the audit to be enabled on the certificate authority
- 5145 (access to the shares) is disabled because it creates a lot of events, see `windows_audit_policy_extra`
- 4105 and 4106 are disabled for the same reason, see `windows_audit_powershell_invocation_logging`
- sysmon does not log the loaded dll (7) and the raw disk accesses (9)
- the events older than 72 hours are not sent when winlogbeat starts
- the conversion to ECS only supports windows in english

### Fields

- The pipelines *move* some fields, search the name used in elasticsearch :

| Windows field | Elasticsearch field |
|---|---|
| Image, NewProcessName | `process.executable` |
| CommandLine | `process.command_line` |
| ParentImage | `process.parent.executable` |
| TargetUserName | `user.name` (depends on the event) |
| IpAddress | `source.ip` |
| ServiceName | `service.name` |
| other fields | `winlog.event_data.<name>` |

- The original text of the event is always in `message`. Set `winlogbeat_include_xml=true` to also keep the raw xml in `event.original`, it uses more disk space

## Disk and memory

- A new index is created every day or every 5GB, and deleted 7 days later. This limits the age of the logs, not the total size
- The elk machine has 4GB of ram. The heaps of elasticsearch and kibana are limited to 1GB each : without this limit kibana is killed when a lot of events are received
- Measured with synthetic events in a container limited to 3.7GB, not in a full lab : 3.2GB used by elasticsearch and kibana, about 0.9KB of disk by event. If you can, give 6GB to the elk machine and increase the heaps

| Setting | Default |
|---|---|
| `elk_retention_delete_after` | 7d |
| `elk_retention_rollover_size` | 5gb |
| `elk_elasticsearch_heap` | 1g |
| `elk_kibana_heap_mb` | 1024 |

- To measure the resources on your computer copy `extensions/elk/scripts/benchmark.py` on the elk machine and launch it during each phase :
```bash
sudo python3 benchmark.py idle 30 >> benchmark.csv
sudo python3 benchmark.py attacks 60 >> benchmark.csv
```

## Detection rules

- The folder `extensions/elk/detections` contains some examples of detection rules for the attacks of the lab

| Rule | Event | Lab exercise |
|---|---|---|
| Kerberoasting with RC4 | Security 4769 | kerberoasting |
| LSASS memory access | Sysmon 10 | mimikatz, procdump, lsassy |
| Remote execution service | System 7045 | psexec, impacket-psexec, impacket-smbexec |

- `sigma/` is the source ([Sigma](https://sigmahq.io) format, can be converted for other products), `elastic/` is the version generated for kibana
- To use them import `elastic/goad_rules.ndjson` in kibana : `Security > Rules > Detection rules > Import rules`. The first execution can take some minutes
- To convert the rules again after a modification :
```bash
pip install sigma-cli==4.2.0 pysigma-backend-elasticsearch==2.3.0
cd extensions/elk/detections
sigma convert -t lucene -p ecs_windows -f siem_rule_ndjson sigma/ > elastic/goad_rules.ndjson
```
- The rules only use the events collected here. The data of an EDR can help to investigate an alert, but a rule must not depend on it

## Troubleshooting

- To launch all the checks again without installing anything (from the `extensions/elk/ansible` folder, with the inventories of your instance) :
```bash
ansible-playbook -i ../../../ad/<lab>/data/inventory -i ../../../workspace/<instance_id>/inventory -i ../../../workspace/<instance_id>/elk_inventory -i ../../../globalsettings.ini install.yml --tags health
```
- Each error gives the failed check and how to fix it. `provision_extension elk` can be launched again at any time
- The winlogbeat logs are in `C:\Program Files\Winlogbeat-Data\Winlogbeat\logs`
