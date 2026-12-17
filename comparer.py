#!/usr/bin/env python3
"""Compare la configuration des NAS et liste tout ce qui diffère (hors nom, IP, n° de série). Lecture seule.
Usage : comparer.py [<ip> ...]      (sans argument : les adresses de DEFAUT ci-dessous)"""
import json, sys
from syno import NAS
DEFAUT = ["172.20.100.2", "172.20.100.3", "172.20.100.4", "172.20.100.6", "172.20.100.7", "172.20.100.8"]
HOSTS = sys.argv[1:] or DEFAUT
def profil(h):
    n = NAS(h); c = n.call
    i = c("SYNO.Core.System", "info")["data"]
    d = c("SYNO.Storage.CGI.Storage", "load_info")["data"]
    eth = {e["ifname"]: e for e in c("SYNO.Core.Network.Ethernet", "list", version=2)["data"]}
    net = c("SYNO.Core.Network", "get")["data"]
    pk = c("SYNO.Core.Package", "list", version=2, additional=["status"])["data"]["packages"]
    perm = c("SYNO.Core.Share.Permission", "list", name="TECHNI", user_group_type="local_user").get("data", {}).get("items", [])
    ls = c("SYNO.FileStation.List", "list", version=2, folder_path="/TECHNI").get("data", {}).get("files", [])
    return {
        "modele": i["model"], "dsm": i["firmware_ver"],
        "disques": sorted((x["model"], x["size_total"]) for x in d["disks"]),
        "groupes": [(p["device_type"], p["status"]) for p in d["storagePools"]],
        "volumes": [(v["fs_type"], v["status"], v["size"]["total"]) for v in d["volumes"]],
        "lan1": ("fixe" if not eth["eth0"]["use_dhcp"] else "dhcp", eth["eth0"]["mask"], eth["eth0"]["status"]),
        "lan2": ("fixe" if not eth["eth1"]["use_dhcp"] else "dhcp", eth["eth1"]["status"]),
        "passerelle_dns": (net["gateway"], net["dns_primary"]),
        "paquets": sorted((p["id"], p["version"], p.get("additional", {}).get("status")) for p in pk),
        "utilisateurs": sorted(u["name"] for u in c("SYNO.Core.User", "list")["data"]["users"]),
        "partages": sorted(s["name"] for s in c("SYNO.Core.Share", "list")["data"]["shares"]),
        "TECHNI": sorted(f["name"] for f in ls if not f["name"].startswith("#")),
        "droits_TECHNI": sorted((p["name"], p["is_writable"], p["is_readonly"], p["is_deny"]) for p in perm),
        "maj_dsm": c("SYNO.Core.Upgrade.Setting", "get", version=4)["data"].get("autoupdate_type"),
        "maj_paquets": c("SYNO.Core.Package.Setting", "get")["data"].get("enable_autoupdate"),
        "maj_dispo": c("SYNO.Core.Upgrade.Server", "check", timeout=60).get("data", {}).get("available"),
        "assistant": {k: c("SYNO.Core.QuickStart.Info", "load_ds_info", version=3)["data"].get(k) for k in ("welcome_hide", "first_admin_login")},
        "lan2_residus": (eth["eth1"]["gateway"], eth["eth1"]["dns"]),
        "region": {k: (c("SYNO.Core.Region.NTP", "get", version=3)["data"]).get(k) for k in ("timezone", "date_format", "time_format", "enable_ntp", "server")},
        "langue": c("SYNO.Core.Region.Language", "get")["data"],
        "certificats": sorted((x.get("desc") or "", bool(x.get("is_default")), len(x.get("services", []))) for x in c("SYNO.Core.Certificate.CRT", "list")["data"]["certificates"]),
        "index_multimedia": sorted((f["path"], sorted(f["types"])) for f in c("SYNO.Core.MediaIndexing.IndexFolder", "get")["data"]["folders"]),
        "droits_apps_TECHNI": sorted((p["name"], p["is_readonly"], p["is_writable"]) for p in c("SYNO.Core.Share.Permission", "list", name="TECHNI", user_group_type="system")["data"]["items"] if p["is_readonly"] or p["is_writable"]),
        "ip_fixe_sur_lan1": eth["eth0"]["ip"] == h, "nom_suit_adresse": net["server_name"] == "TECH_NAS_0" + h.split(".")[-1],
    }
P = {h: profil(h) for h in HOSTS}
diffs = 0
for k in P[HOSTS[0]]:
    vals = {h: json.dumps(P[h][k], ensure_ascii=False, sort_keys=True) for h in HOSTS}
    if len(set(vals.values())) == 1:
        print(f"IDENTIQUE  {k}: {vals[HOSTS[0]][:150]}")
    else:
        diffs += 1; print(f"DIFFERENT  {k}:")
        for h in HOSTS: print(f"     {h}: {vals[h][:300]}")
print(f"{diffs} différence(s)")
