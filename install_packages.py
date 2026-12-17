#!/usr/bin/env python3
"""Installe des paquets du centre de paquets Synology (avec leurs dépendances) sur un ou plusieurs NAS.
Usage : install_packages.py <ip>[,<ip>...] <paquet> [<paquet> ...]     (relançable : ignore ce qui est déjà installé)
Option --maj : met aussi à niveau tous les paquets installés dont le serveur propose une autre version."""
import sys, time, json, threading
from syno import NAS

def run(ip, wanted):
    log = lambda m: print(f"{ip} : {m}", flush=True)
    try:
        n = NAS(ip)
        srv = {p["id"]: p for p in n.call("SYNO.Core.Package.Server", "list", version=2, blforcereload=True, blloadothers=False, timeout=180)["data"]["packages"]}
        def installed():                    # la liste peut échouer pendant qu'un paquet redémarre des services : on réessaie
            nonlocal n
            for _ in range(20):
                try:
                    return {p["id"] for p in n.call("SYNO.Core.Package", "list", version=2)["data"]["packages"]}
                except Exception:
                    time.sleep(6)
                    try: n = NAS(ip)
                    except Exception: pass
            raise RuntimeError("liste des paquets illisible")
        order = []
        def add(pid):                       # dépendances d'abord
            if pid in order: return
            if pid not in srv: raise RuntimeError(f"paquet inconnu du serveur : {pid}")
            for dep in (srv[pid].get("deppkgs") or {}): add(dep)
            order.append(pid)
        for w in wanted: add(w)
        def versions():
            installed()                     # attend que la liste soit lisible
            return {p["id"]: p.get("version") for p in n.call("SYNO.Core.Package", "list", version=2)["data"]["packages"]}
        have = versions()
        if UPGRADE_ALL:                     # tout paquet installé dont le serveur propose une autre version
            order += [pid for pid, v in have.items() if pid in srv and srv[pid]["version"] != v and pid not in order]
        for pid in order:
            p = srv[pid]
            op = "install"
            if pid in have:
                if have[pid] == p["version"] or not UPGRADE_ALL: log(f"{pid} déjà installé ({have[pid]})"); continue
                op = "upgrade"
            r = n.call("SYNO.Core.Package.Installation", op, timeout=3600, name=pid, is_syno=(p.get("source") == "syno"),
                       beta=bool(p.get("beta")), url=p["link"], checksum=p["md5"], filesize=p["size"], type=p.get("type", 0),
                       blqinst=True, operation=op)
            if not r.get("success"): log(f"{pid} téléchargement refusé {json.dumps(r.get('error'))}"); return
            tid = r["data"].get("taskid")
            for _ in range(900):
                time.sleep(2)
                s = n.call("SYNO.Core.Package.Installation", "status", task_id=tid)
                d = s.get("data", {})
                if not s.get("success") or d.get("finished") or d.get("progress", 0) < 0: break
            if not s.get("success") or not d.get("finished"):
                log(f"{pid} téléchargement en échec {json.dumps(s)[:200]}"); return
            r = n.call("SYNO.Core.Package.Installation", op, timeout=3600, name=pid, blqinst=True, volume_path="/volume1",
                       is_syno=(p.get("source") == "syno"), beta=bool(p.get("beta")), installrunpackage=True)
            if not r.get("success"): log(f"{pid} installation refusée {json.dumps(r.get('error'))}"); return
            for _ in range(600):
                time.sleep(3)
                if versions().get(pid) == p["version"]: break
            else:
                log(f"{pid} : toujours pas en version {p['version']} après 30 min"); return
            log(f"{pid} {p['version']} {'mis à niveau' if op == 'upgrade' else 'installé'}")
        st = {p["id"]: p.get("additional", {}).get("status") for p in n.call("SYNO.Core.Package", "list", version=2, additional=["status"])["data"]["packages"]}
        log("état : " + ", ".join(f"{pid}={st.get(pid)}" for pid in order))
    except Exception as e:
        log(f"ERREUR {e}")

UPGRADE_ALL = "--maj" in sys.argv
args = [a for a in sys.argv[1:] if a != "--maj"]
ips, pkgs = args[0].split(","), args[1:]
ts = [threading.Thread(target=run, args=(ip, pkgs)) for ip in ips]
[t.start() for t in ts]; [t.join() for t in ts]
