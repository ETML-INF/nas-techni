#!/usr/bin/env python3
"""Remet le stockage d'un NAS à l'état de référence : un groupe SHR + un volume Btrfs (création rapide DSM).
ATTENTION : supprime les volumes et groupes existants. Usage : storage_reset.py <ip> [<ip> ...]"""
import sys, time, json, threading
from syno import NAS

def info(n):
    d = n.call("SYNO.Storage.CGI.Storage", "load_info")["data"]
    return d["storagePools"], d["volumes"]

def wait(n, cond, label, tries=45):
    for _ in range(tries):
        time.sleep(4)
        p, v = info(n)
        if cond(p, v): return True
    print(f"{n.ip} : délai dépassé ({label})"); return False

def reset(ip):
    try:
        n = NAS(ip)
        pools, vols = info(n)
        if len(pools) == 1 and pools[0].get("device_type", "").startswith("shr") and len(vols) == 1 and not any(
                x["name"] for x in n.call("SYNO.Core.Share", "list")["data"]["shares"]):
            print(f"{ip} : déjà SHR + 1 volume vide, rien à faire"); return
        if vols:
            r = n.call("SYNO.Storage.CGI.Volume", "delete", space_id=[v["id"] for v in vols], force=True)
            print(f"{ip} : suppression volume(s) {[v['id'] for v in vols]} -> {r.get('success')} {r.get('error','')}")
            if not wait(n, lambda p, v: not v, "suppression volume"): return
        pools, _ = info(n)
        for p in pools:
            r = n.call("SYNO.Storage.CGI.Pool", "delete", space_id=p["id"], force=True)
            print(f"{ip} : suppression groupe {p['id']} -> {r.get('success')} {r.get('error','')}")
        if pools and not wait(n, lambda p, v: not p, "suppression groupe"): return
        r = n.call("SYNO.Storage.CGI.Volume.Installer", "quick_create_precheck")
        if not r.get("data", {}).get("result"):
            print(f"{ip} : pré-vérification de création refusée {json.dumps(r)}"); return
        r = n.call("SYNO.Storage.CGI.Volume.Installer", "quick_create")
        print(f"{ip} : création SHR + Btrfs -> {r.get('data',{}).get('result')}")
        wait(n, lambda p, v: p and v and v[0].get("status") != "creating", "création")
        pools, vols = info(n)
        print(f"{ip} : FINAL groupes {[(p['id'],p['device_type'],p['status']) for p in pools]} volumes {[(v['id'],v['fs_type'],v['status']) for v in vols]}")
    except Exception as e:
        print(f"{ip} : ERREUR {e}")

ts = [threading.Thread(target=reset, args=(ip,)) for ip in sys.argv[1:]]
[t.start() for t in ts]; [t.join() for t in ts]
