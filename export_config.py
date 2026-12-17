#!/usr/bin/env python3
"""Exporte la configuration DSM d'un NAS dans un fichier .dss (Panneau de configuration > Mise à jour et restauration > Sauvegarde de configuration).
Usage : export_config.py <ip> <fichier_sortie.dss>"""
import sys, time, json, urllib.request, urllib.parse
from syno import NAS
ip, out = sys.argv[1], sys.argv[2]
n = NAS(ip)
items = n.call("SYNO.Backup.Config.Backup", "list")
print("éléments sauvegardés :", ", ".join(s.get("id", "?") for s in items.get("data", {}).get("services", [])))
r = n.call("SYNO.Backup.Config.Backup", "start")
if not r.get("success"): sys.exit(f"démarrage refusé : {json.dumps(r)}")
tid = r["data"]["task_id"]
for _ in range(120):
    time.sleep(1)
    s = n.call("SYNO.Backup.Config.Backup", "status", task_id=tid)
    if not s.get("success"): sys.exit(f"échec : {json.dumps(s)}")
    if s["data"].get("finish"): break
q = urllib.parse.urlencode({"api": "SYNO.Backup.Config.Backup", "version": 1, "method": "download", "task_id": json.dumps(tid), "SynoToken": n.tok})
data = n.op.open(urllib.request.Request(n.base + "?" + q, headers={"X-SYNO-TOKEN": n.tok}), timeout=120).read()
open(out, "wb").write(data)
print(f"{ip} : {len(data)} octets écrits dans {out}")
