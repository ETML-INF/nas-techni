#!/usr/bin/env python3
"""Relevé (lecture seule) de l'état des NAS. Usage : etat.py [<ip> ...]   (sans argument : les six adresses par défaut)"""
import sys
from syno import NAS
for ip in sys.argv[1:] or ["172.20.100.2", "172.20.100.3", "172.20.100.4", "172.20.100.6", "172.20.100.7", "172.20.100.8"]:
    try:
        n = NAS(ip)
        i = n.call("SYNO.Core.System", "info")["data"]
        e = [x for x in n.call("SYNO.Core.Network.Ethernet", "list", version=2)["data"] if x["status"] == "connected"][0]
        net = n.call("SYNO.Core.Network", "get")["data"]
        d = n.call("SYNO.Storage.CGI.Storage", "load_info")["data"]
        p = d["storagePools"][0] if d["storagePools"] else {}
        sh = [x["name"] for x in n.call("SYNO.Core.Share", "list")["data"]["shares"]]
        us = sorted(u["name"] for u in n.call("SYNO.Core.User", "list")["data"]["users"] if u["name"].startswith("USER_"))
        ls = n.call("SYNO.FileStation.List", "list", version=2, folder_path="/TECHNI")
        subs = sorted(f["name"] for f in ls.get("data", {}).get("files", []) if not f["name"].startswith("#"))
        print(f"{ip} {net['server_name']} | {i['firmware_ver']} | {e['ifname']} {e['speed']}M fixe={not e['use_dhcp']} | "
              f"{p.get('device_type')} {p.get('status')} {p.get('progress', {}).get('percent', '')}% | "
              f"partages {sh} {subs} | {len(us)} utilisateurs")
    except Exception as ex:
        print(ip, "ERREUR", str(ex)[:150])
