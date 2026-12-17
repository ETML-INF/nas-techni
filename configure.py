#!/usr/bin/env python3
"""Configuration commune des NAS : IP fixe (adresse actuelle), 6 utilisateurs, partage TECHNI + sous-dossiers.
Usage : configure.py <ip> [<ip> ...]   (idempotent, exécuté en parallèle)"""
import sys, json, time, threading
from syno import NAS

ANCIENS_NOMS = {"USER_TECH_NAS_02": "USER_1", "USER_TECH_NAS_03": "USER_2", "USER_TECH_NAS_04": "USER_3",
                "USER_TECH_NAS_06": "USER_4", "USER_TECH_NAS_07": "USER_5", "USER_TECH_NAS_08": "USER_6"}
APPS_LECTURE = ["emby", "PlexMediaServer", "MinimServer"]     # comptes système des applications tierces
SHARE = "TECHNI"; SUBS = ["Rushes", "Sources Vidéos", "Sources Sons"]
import os
USERS = [] if os.environ.get("SANS_UTILISATEURS") else [l.split() for l in open("users.txt") if l.strip()]

def ok(r): return "ok" if r.get("success") else f"ECHEC {json.dumps(r.get('error'))}"

def configure(ip):
    out = []
    try:
        n = NAS(ip)
        # 1. Réseau : IP fixe sur LAN 1 (eth0) avec l'adresse actuelle ; LAN 2 (eth1) laissé en DHCP, sans configuration
        eths = {e["ifname"]: e for e in n.call("SYNO.Core.Network.Ethernet", "list", version=2)["data"]}
        e0, e1 = eths["eth0"], eths["eth1"]
        if e0["status"] != "connected" or e0["ip"] != ip:
            out.append("réseau : le NAS n'est pas joint par LAN 1 (eth0), réseau non modifié -> rebrancher sur LAN 1")
        elif not e0["use_dhcp"] and e1["use_dhcp"]:
            out.append("réseau : déjà en IP fixe sur LAN 1, LAN 2 en DHCP")
        else:
            net = n.call("SYNO.Core.Network", "get")["data"]
            gw, dns = e0["gateway"] or net["gateway"], e0["dns"] or net["dns_primary"]
            # DSM refuse (erreur 4312) une IP fixe déjà retenue par l'autre port, même débranché :
            # on donne d'abord à LAN 2 une adresse neutre, on le remet en DHCP, puis on fixe LAN 1.
            if e1["ip"] == ip:
                n.call("SYNO.Core.Network.Ethernet", "set", configs=[{"ifname": "eth1", "use_dhcp": False,
                       "ip": "169.254.100." + ip.split(".")[-1], "mask": "255.255.0.0", "gateway": "", "dns": ""}])
                time.sleep(2)
            n.call("SYNO.Core.Network.Ethernet", "set", configs=[{"ifname": "eth1", "use_dhcp": True}])
            time.sleep(2)
            r = n.call("SYNO.Core.Network.Ethernet", "set", configs=[{"ifname": "eth0", "use_dhcp": False, "ip": ip, "mask": e0["mask"],
                       "gateway": gw, "dns": dns, "mtu": e0["mtu_config"], "enable_vlan": False, "vlan_id": 0}])
            out.append(f"réseau : IP fixe {ip} sur LAN 1, LAN 2 remis en DHCP -> {ok(r)}")
        # 1a. LAN 2 inutilisé : aucune passerelle ni DNS résiduels (reste d'une ancienne IP fixe sur ce port)
        e1 = [e for e in n.call("SYNO.Core.Network.Ethernet", "list", version=2)["data"] if e["ifname"] == "eth1"][0]
        if e1["status"] != "connected" and e1["use_dhcp"] and (e1["gateway"] or e1["dns"]):
            n.call("SYNO.Core.Network.Ethernet", "set", configs=[{"ifname": "eth1", "use_dhcp": False,
                   "ip": "169.254.100." + ip.split(".")[-1], "mask": "255.255.0.0", "gateway": "", "dns": ""}])
            time.sleep(2)
            r = n.call("SYNO.Core.Network.Ethernet", "set", configs=[{"ifname": "eth1", "use_dhcp": True}])
            out.append(f"réseau : LAN 2 nettoyé (passerelle/DNS résiduels) -> {ok(r)}")
        # 1a'. Région : fuseau horaire de la Suisse (liste DSM : « Amsterdam, Berlin, Rome... » GMT+1) et format de date/heure
        r = n.call("SYNO.Core.Region.NTP", "setzone", timezone="Amsterdam")
        r2 = n.call("SYNO.Core.Region.NTP.DateTimeFormat", "set", date_format="d-m-Y", time_format="H:i")
        out.append(f"région : fuseau GMT+1 {ok(r)}, format de date jj-mm-aaaa {ok(r2)}")
        # 1b. Mises à jour : notification seulement, installation manuelle (les 6 NAS restent identiques)
        r = n.call("SYNO.Core.Upgrade.Setting", "set", version=4, autoupdate_type="notify")
        r2 = n.call("SYNO.Core.Package.Setting", "set", enable_autoupdate=False)
        out.append(f"mises à jour : manuelles (DSM {ok(r)}, paquets {ok(r2)})")
        # 1c. Assistant de bienvenue : fermé, avec les mêmes réponses partout
        #     (pas de compte Synology, pas de statistiques d'utilisation, pas de double authentification imposée)
        rs = [n.call("SYNO.Core.DataCollect", "set", enable=False),
              n.call("SYNO.Core.QuickStart.Info", "set_udc", udc_value="7.4.1"),
              n.call("SYNO.Core.QuickStart.Info", "hide_welcome"),
              n.call("SYNO.Core.QuickStart.Info", "hide_welcome", hide_first_admin=True)]
        out.append("assistant de bienvenue : fermé -> " + ("ok" if all(r.get("success") for r in rs) else "ECHEC " + json.dumps([r.get("error") for r in rs])))
        # 2. utilisateurs (les anciens noms USER_TECH_NAS_0x sont renommés, uid et droits conservés)
        have = {u["name"] for u in n.call("SYNO.Core.User", "list")["data"]["users"]}
        for old, new in ANCIENS_NOMS.items():
            if old in have and new not in have:
                r = n.call("SYNO.Core.User", "set", name=old, new_name=new)
                out.append(f"utilisateur {old} renommé en {new} -> {ok(r)}")
        have = {u["name"] for u in n.call("SYNO.Core.User", "list")["data"]["users"]}
        for name, pw in USERS:
            if name in have: continue
            r = n.call("SYNO.Core.User", "create", name=name, password=pw, cannot_chg_passwd=False, expired="normal")
            out.append(f"utilisateur {name} -> {ok(r)}")
        # 3. dossier partagé + sous-dossiers
        shares = {s["name"] for s in n.call("SYNO.Core.Share", "list")["data"]["shares"]}
        if SHARE not in shares:
            r = n.call("SYNO.Core.Share", "create", name=SHARE, shareinfo={"name": SHARE, "vol_path": "/volume1", "desc": "Techniscénistes",
                       "enable_recycle_bin": True, "recycle_bin_admin_only": False, "hidden": False})
            out.append(f"partage {SHARE} -> {ok(r)}")
        for sub in SUBS:
            r = n.call("SYNO.FileStation.CreateFolder", "create", version=2, folder_path=[f"/{SHARE}"], name=[sub], force_parent=False)
            exists = any(e.get("code") == 414 for e in (r.get("error") or {}).get("errors", []))
            out.append(f"dossier {SHARE}/{sub} -> {'déjà présent' if exists else ok(r)}")
        # 4. droits lecture/écriture pour les 6 utilisateurs
        if not USERS: raise SystemExit
        perms = [{"name": name, "is_readonly": False, "is_writable": True, "is_deny": False} for name, _ in USERS]
        r = n.call("SYNO.Core.Share.Permission", "set", name=SHARE, user_group_type="local_user", permissions=perms)
        out.append(f"droits {SHARE} (lecture/écriture x{len(perms)}) -> {ok(r)}")
        # 5. TECHNI visible par les applications multimédia
        #    - indexation DSM (Audio Station, Media Server, Synology Photos) : TECHNI ajouté aux dossiers indexés
        #    - Plex, Emby, MinimServer : lecture seule sur TECHNI pour leur compte système
        folders = n.call("SYNO.Core.MediaIndexing.IndexFolder", "get")["data"]["folders"]
        if not any(f["path"] == f"/{SHARE}" for f in folders):
            r = n.call("SYNO.Core.MediaIndexing.IndexFolder", "set", folders=folders + [{"name": SHARE, "path": f"/{SHARE}", "types": ["music", "photo", "video"]}])
            out.append(f"indexation multimédia de {SHARE} -> {ok(r)}")
        r = n.call("SYNO.Core.Share.Permission", "set", name=SHARE, user_group_type="system",
                   permissions=[{"name": a, "is_readonly": True, "is_writable": False, "is_deny": False} for a in APPS_LECTURE])
        out.append(f"lecture de {SHARE} pour {', '.join(APPS_LECTURE)} -> {ok(r)}")
    except SystemExit:
        out.append("utilisateurs et droits : ignorés (SANS_UTILISATEURS)")
    except Exception as e:
        out.append(f"ERREUR {e}")
    print(f"=== {ip}\n  " + "\n  ".join(out), flush=True)

ts = [threading.Thread(target=configure, args=(ip,)) for ip in sys.argv[1:]]
[t.start() for t in ts]; [t.join() for t in ts]
