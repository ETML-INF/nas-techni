#!/usr/bin/env python3
"""Arrêt propre des NAS. Usage : shutdown.py <ip> [<ip> ...]"""
import sys, threading
from syno import NAS
def stop(ip):
    try: print(ip, "arrêt demandé ->", NAS(ip).call("SYNO.Core.System", "shutdown").get("success"))
    except Exception as e: print(ip, "ERREUR", e)
ts=[threading.Thread(target=stop,args=(ip,)) for ip in sys.argv[1:]]; [t.start() for t in ts]; [t.join() for t in ts]
