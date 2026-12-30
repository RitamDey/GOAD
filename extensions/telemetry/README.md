# TELEMETRY extension

- Extension Name: telemetry
- Description: Configure the logs created by the windows and linux computers of the lab (sysmon, audit policy, powershell, applocker in audit mode, auditd)
- Machine name : no new machine
- Compatible with labs : *

This extension only creates the logs on the computers. To send them to a server use the `elk`, `wazuh` or `elastic-edr` extension.

## Install

```
instance_id> install_extension telemetry
```

## With the elk, wazuh and elastic-edr extensions

- **It replaces their settings** : the version and the configuration of sysmon, the audit policy, the powershell logs and the applocker policy.
- **Install it after them.** After each `install_extension` or `provision_extension` of one of them, launch it again, or they can put back some of their settings :
```
instance_id> provision_extension telemetry
```
- With `elk`, the message "another tool changed the sysmon configuration" of the health checks is normal. Do not launch `provision_extension elk` to fix it.
- There is no uninstall. Take a snapshot of the virtual machines before the installation if you want to go back.

## Documentation

- [docs/mkdocs/docs/extensions/telemetry.md](../../docs/mkdocs/docs/extensions/telemetry.md)
- all the settings : [ansible/roles/telemetry_common/defaults/main.yml](ansible/roles/telemetry_common/defaults/main.yml)

## Credits

- https://github.com/SwiftOnSecurity/sysmon-config (CC BY 4.0), modified
- https://github.com/Neo23x0/auditd (Apache-2.0)
