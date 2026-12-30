# WAZUH extension

- Extension Name: wazuh
- Description: Add a wazuh 4.14.12 server and an agent on all the domain computers + SOCFortress rules (https://github.com/socfortress/Wazuh-Rules)
- Machine name : {{lab_name}}-WAZUH
- Compatible with labs : *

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

## Access

- dashboard : https://{{ip_range}}.51, user `admin`, password `SuperSecure67?`
- api : https://{{ip_range}}.51:55000, user `wazuh`, password `SuperSecure67?`

These passwords are public and only for the lab, do not use them anywhere else. To change them modify `vars/lab_credentials.yml`.

## Documentation

- [docs/mkdocs/docs/extensions/wazuh.md](../../docs/mkdocs/docs/extensions/wazuh.md)

## credits
- https://github.com/aleemladha (https://github.com/Orange-Cyberdefense/GOAD/pull/215)
- https://github.com/socfortress/Wazuh-Rules
