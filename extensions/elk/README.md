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
- sysmon and winlogbeat agent on all the windows domain computers

## Access

- kibana : https://{{ip_range}}.50:5601
- user : elastic
- password : `sudo cat /etc/goad-elk/elastic` on the elk vm

## Documentation

- [docs/mkdocs/docs/extensions/elk.md](../../docs/mkdocs/docs/extensions/elk.md)


## Uninstall

- Not implemented yet
