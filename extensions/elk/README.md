# ELK extension

- Extension Name: elk
- Description: Add an ELK to the current lab
- Machine name : {{lab_name}}-ELK
- Compatible with labs : *

## prerequisites

On ludus prepare template :
```
ludus templates add -d ubuntu-22.04-x64-server
ludus templates build
```

## Install

```
instance_id> install_extension elk
```

- machine: {{lab_name}}-ELK
- filebeat agent domain computer machines


## With the telemetry extension

The `telemetry` extension replaces the sysmon and audit settings of this extension. Install it after this one, and launch `provision_extension telemetry` again after each `provision_extension elk`. See the [telemetry extension](../telemetry/README.md).
If the health checks display "another tool changed the sysmon configuration" this is normal, do not launch `provision_extension elk` to fix it.

## Uninstall

- Not implemented yet
