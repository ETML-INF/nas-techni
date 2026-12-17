#!/usr/bin/env python3
"""Restaure sur un NAS une configuration exportée en .dss (voir export_config.py).
Usage : restore_config.py <ip> <fichier.dss> [<service> ...]
Sans liste de services : user group share region (comptes, groupes, dossiers partagés et droits, région).
Ne pas restaurer network_interface depuis le .dss d'un autre NAS : il reprendrait son adresse IP."""
import sys, json, time, uuid, urllib.request
from syno import NAS

ip, dss = sys.argv[1], sys.argv[2]
services = sys.argv[3:] or ["user", "group", "share", "region"]
n = NAS(ip)

# 1. envoi du fichier (formulaire multipart, comme l'assistant de restauration de DSM)
b = "----" + uuid.uuid4().hex
champ = lambda k, v: f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
body = b"".join(champ(k, v) for k, v in (("api", "SYNO.Backup.Config.Restore"), ("method", "upload"), ("version", "1"), ("restore_type", '"local"')))
body += (f'--{b}\r\nContent-Disposition: form-data; name="dss_file"; filename="config.dss"\r\n'
         f'Content-Type: application/octet-stream\r\n\r\n').encode() + open(dss, "rb").read() + f"\r\n--{b}--\r\n".encode()
req = urllib.request.Request(n.base + "?api=SYNO.Backup.Config.Restore&method=upload&version=1", data=body,
                             headers={"Content-Type": "multipart/form-data; boundary=" + b, "X-SYNO-TOKEN": n.tok})
r = json.loads(n.op.open(req, timeout=120).read().decode())
if not r.get("success"): sys.exit(f"{ip} : envoi refusé {json.dumps(r)}")
dss_id = r["data"]["dss_id"]
print(f"{ip} : fichier accepté ({r['data'].get('dss_version')})")

# 2. vérification préalable, puis lancement
params = dict(dss_id=dss_id, overwrite=True, category_or_service_ids=services)
c = n.call("SYNO.Backup.Config.Restore", "check", **params)
if not c.get("success"): sys.exit(f"{ip} : vérification refusée {json.dumps(c)}")
r = n.call("SYNO.Backup.Config.Restore", "start", **params)
if not r.get("success"): sys.exit(f"{ip} : restauration refusée {json.dumps(r)}")
tid = r["data"]["task_id"]
print(f"{ip} : restauration lancée pour {', '.join(services)}")

# 3. suivi (la session peut être coupée pendant que DSM recharge ses services)
for _ in range(120):
    time.sleep(3)
    try:
        s = n.call("SYNO.Backup.Config.Restore", "status", task_id=tid)
    except Exception:
        try: n = NAS(ip)
        except Exception: pass
        continue
    d = s.get("data", {})
    if not s.get("success"): print(f"{ip} : état illisible {json.dumps(s)[:200]}"); break
    if d.get("finish") or d.get("status") in ("finish", "done", "success"):
        print(f"{ip} : restauration terminée {json.dumps(d)[:300]}"); break
else:
    print(f"{ip} : pas de fin signalée après 6 minutes")
