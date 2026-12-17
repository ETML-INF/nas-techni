#!/usr/bin/env python3
"""Démarre tous les paquets arrêtés (utile après une coupure de courant : DSM ne les relance pas tout seul).
Usage : start_packages.py <ip> [<ip> ...]"""
import sys, time, threading
from syno import NAS
ORDRE = ["Node.js_v20", "Node.js_v26", "SynologyApplicationService", "CodecPack"]     # dépendances d'abord
def run(ip):
    try:
        n = NAS(ip)
        st = lambda: {p["id"]: p.get("additional", {}).get("status") for p in n.call("SYNO.Core.Package", "list", version=2, additional=["status"])["data"]["packages"]}
        for tour in range(4):
            stopped = [k for k, v in st().items() if v != "running"]
            if not stopped: break
            for pid in sorted(stopped, key=lambda k: ORDRE.index(k) if k in ORDRE else 99):
                n.call("SYNO.Core.Package.Control", "start", id=pid, timeout=300)
                for _ in range(40):
                    time.sleep(3)
                    if st().get(pid) == "running": break
        rest = {k: v for k, v in st().items() if v != "running"}
        print(f"{ip} : {'tous les paquets sont démarrés' if not rest else 'encore arrêtés : ' + str(rest)}", flush=True)
    except Exception as e:
        print(f"{ip} : ERREUR {e}", flush=True)
ts = [threading.Thread(target=run, args=(ip,)) for ip in sys.argv[1:]]
[t.start() for t in ts]; [t.join() for t in ts]
