# WAZUH extension

- Extension Name: wazuh
- Description: Add wazuh free EDR server and agent on all the domain computers + soc fortress rules (https://github.com/socfortress/Wazuh-Rules)
- Machine name : {{lab_name}}-WAZUH
- Compatible with labs : *

## With the telemetry extension

The `telemetry` extension replaces the audit settings of this extension, and installs sysmon. Install it after this one, and launch `provision_extension telemetry` again after each `provision_extension wazuh`. See the [telemetry extension](../telemetry/README.md).

## prerequisites

On ludus prepare template :
```
ludus templates add -d ubuntu-22.04-x64-server
ludus templates build
```

## Install
```
instance_id> install_extension wazuh
```


## credits
- https://github.com/aleemladha (https://github.com/Orange-Cyberdefense/GOAD/pull/215)