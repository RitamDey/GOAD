# telemetry

- Extension name : `telemetry`
- Description : Configure the logs created by the windows and linux computers of the lab
- Compatibility : *
- Providers : all, no machine is added

The extension only creates the logs on the computers. They are sent to a server by the [elk](elk.md), [wazuh](wazuh.md) or elastic-edr extension.

## Installation

- select your instance
```
load <instance_id>
```

- install the extension, after the one used to collect the logs
```
install_extension telemetry
```

- if something goes wrong and you just need to relaunch the provision
```
provision_extension telemetry
```

At the end the state of each computer is displayed :

```
dc01
  OK    sysmon : System Monitor v15.21, config 3F1C0A9B7E52
  OK    audit policy : 28 subcategories
  OK    command line in 4688
  OK    powershell logs : 4103 : 1, 4104 : 1
  OK    applocker : audit only
lx01
  OK    auditd : 207 rules, 0 events lost
  OK    system logs : auth.log, syslog
  OK    journal : kept after a restart
  OK    ssh : log level VERBOSE
```

It only checks that the computers create the logs, not that a server receives them.

## With the elk, wazuh and elastic-edr extensions

These extensions also configure some of the logs. The telemetry extension replaces their settings :

- **install it after them**, and launch `provision_extension telemetry` again after each installation or provision of one of them. If not :
    - elk puts back its own version and configuration of sysmon
    - elastic-edr puts back its applocker policy and enables the events 4105 and 4106 (very verbose)
- everything enabled by their audit policy is also enabled by this extension
- the health checks of elk display "another tool changed the sysmon configuration", this is normal. Do not launch `provision_extension elk` to fix it
- when another version of sysmon is replaced, the log agents (winlogbeat, WazuhSvc and elastic-agent) are restarted if they were running

There is no uninstall : take a snapshot of the virtual machines before the installation if you want to go back. To launch the
provision of the other extension again only restores a part of its settings.

## Logs

### Windows (all the computers of the domain)

| Event log | Content |
| --- | --- |
| Microsoft-Windows-Sysmon/Operational | processes (1), network (3), drivers and dll (6, 7), access to lsass (10), files (11, 15, 23), registry (12, 13), named pipes (17, 18), wmi (19 to 21), dns (22), process tampering (25) |
| Security | logons and kerberos, users, groups and computers, active directory objects, adcs, processes with their command line (4688), scheduled tasks, services, audit policy |
| Windows PowerShell | start of powershell (400, 600) |
| Microsoft-Windows-PowerShell/Operational | commands (4103) and content of the scripts (4104) |
| Microsoft-Windows-AppLocker/* | programs, scripts, installers and packages started from an unusual folder (8003, 8006, 8021, 8024). Nothing is blocked |

- The events 4662 (dcsync) and 5136 (modification of an object) also need an audit rule (SACL) on the objects of the domain. The
  installation displays if the root of the domain has these rules, but does not add them : the permissions are a part of the attack
  paths of the lab.
- If a computer already has an applocker policy that really blocks programs, it is not replaced.
- Sysmon is not in the repository, its license does not allow it. It is downloaded one time on the computer running ansible.

### Linux (the computers of the `linux_domain` group : lx01)

| File | Content |
| --- | --- |
| /var/log/audit/audit.log | processes, network connections, modification of the system files, accounts, ssh, cron, systemd... (rules of [Neo23x0/auditd](https://github.com/Neo23x0/auditd)), and reads of the keytab, of the sssd cache and of /etc/shadow (keys goad_keytab, goad_sssd and goad_shadow) |
| /var/log/auth.log | ssh with the fingerprint of the keys, sudo, su, sssd |
| /var/log/syslog | services, and sysmon if it is enabled |
| /var/log/journal | the journal, kept after a restart |

- The files in /var/log/audit use 250 MB at most, and can be read by the members of the `adm` group.
- With wazuh, the commands of the connected users keep the key of wazuh (audit-wazuh-c), needed by its alerts. The other processes have
  the key process_creation.
- The kerberos tickets of the users (/tmp/krb5cc_*) are not watched : auditd does not support `*` in the paths.
- To add another linux machine of the lab (elk, wazuh, guacamole...), write its name in a `[telemetry_linux]` section of
  `extensions/telemetry/inventory`.

## Which logs are collected by each extension

| Logs | elastic-edr | elk | wazuh |
| --- | --- | --- | --- |
| Security | yes | yes | yes |
| Sysmon and PowerShell | yes | yes | since the version 4.14 |
| AppLocker | yes | no | no |
| linux : auth.log and syslog | no | no | yes |
| linux : auditd | no | no | since the version 4.14 |

The logs not collected are still on the computers, and can be read there.

## Settings

All the settings are in `extensions/telemetry/ansible/roles/telemetry_common/defaults/main.yml`. To change them write the new value in
the `[all:vars]` section of `globalsettings.ini`, then launch `provision_extension telemetry`.

| Setting | Default | |
| --- | --- | --- |
| telemetry_windows_sysmon, telemetry_windows_audit, telemetry_windows_applocker | true | what to configure on windows |
| telemetry_linux_auditd, telemetry_linux_logs | true | what to configure on linux |
| telemetry_linux_sysmon | false | also install [sysmon for linux](https://github.com/microsoft/SysmonForLinux). auditd already logs the processes, and lx01 only has 1 GB of memory |
| sysmon_network_telemetry | high_signal | `broad` : all the network connections |
| sysmon_dns_telemetry | filtered | `broad` : also the domains of microsoft, cdn and advertising |
| applocker_enable_dll_collection | false | log the dll too, very verbose |
| windows_audit_policy_extra | [] | other audit subcategories |
| windows_audit_powershell_invocation_logging | false | events 4105 and 4106, very verbose |

To set false does not remove what is already configured, the extension only stops to manage it.
