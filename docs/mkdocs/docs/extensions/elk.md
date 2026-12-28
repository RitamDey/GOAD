# elk

- Extension name : `elk`
- Compatibility  : `*`
- Providers : virtualbox/azure/vmware/aws/ludus
- Add a machine  : elk  (ip_range.50)

- Install elasticsearch and kibana on the elk machine
- Install sysmon and winlogbeat on all the windows domain computers, winlogbeat sends the events directly to elasticsearch
- Infos : log encyclopedia : https://www.ultimatewindowssecurity.com/securitylog/encyclopedia/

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

## Install

- select your instance
```
load <instance_id>
```

- install the elk extension
```
install_extension elk
```

## Access

- Kibana : http://{{ip_range}}.50:5601 (example with the default ip range : http://192.168.56.50:5601)
- There is no authentication : no username or password is needed
- To read the events open `Analytics > Discover` and select the `winlogbeat-*` index pattern
- On aws and azure the elk machine is only reachable from the lab network, use `ssh_jumpbox_proxy <proxy_port>` in the goad console and set it as socks proxy in your browser

!!! warning
    Elasticsearch (port 9200) and kibana (port 5601) are open without authentication to all the machines of the lab network
