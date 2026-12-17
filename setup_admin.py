#!/usr/bin/env python3
"""Premier démarrage DSM 7 : nom du NAS + compte administrateur (équivalent de l'assistant de bienvenue).
Usage : setup_admin.py <ip> <nom_nas> <login> <fichier_mot_de_passe>"""
import sys, json, re, secrets, string, urllib.request, urllib.parse, http.cookiejar

ip, name, login, pwfile = sys.argv[1:5]
pw = open(pwfile).read().strip()
base = f"http://{ip}:5000"
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

page = op.open(base + "/", timeout=15).read().decode("utf-8", "replace")
if "logined-default-admin" not in page:
    sys.exit(f"{ip} : pas en attente de premier démarrage (déjà configuré ?), rien fait")
js = op.open(base + "/webapi/entry.cgi?api=SYNO.Core.Desktop.SessionData&version=1&method=getjs", timeout=15).read().decode()
tok = re.search(r'"SynoToken"\s*:\s*"([^"]+)"', js)
tok = tok.group(1) if tok else ""

def call(params):
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(base + "/webapi/entry.cgi", data=data, headers={"X-SYNO-TOKEN": tok})
    return json.loads(op.open(req, timeout=120).read().decode())

# Mot de passe jetable pour le compte "admin" d'origine, désactivé juste après : personne n'a besoin de le connaître.
# La politique de DSM exige minuscule, majuscule, chiffre et caractère spécial : on tire au moins un caractère
# de chaque famille, on complète au hasard jusqu'à 32, puis on mélange (aucune partie fixe).
_familles = [string.ascii_lowercase, string.ascii_uppercase, string.digits, "!#$%*+-=?@_"]
_car = [secrets.choice(f) for f in _familles] + [secrets.choice("".join(_familles)) for _ in range(28)]
secrets.SystemRandom().shuffle(_car)
rnd = "".join(_car)
steps = [
    {"api": "SYNO.Core.Security.AutoBlock", "method": "set", "version": 1, "attempts": 10, "enable": True, "enable_expire": False, "within_mins": 5},
    {"api": "SYNO.Core.Network", "method": "set", "version": 1, "server_name": name},
    {"api": "SYNO.Core.User", "method": "set", "version": 1, "name": "admin", "password": rnd},
    {"api": "SYNO.Core.User", "method": "create", "version": 1, "name": login, "password": pw},
    {"api": "SYNO.Core.Group.Member", "method": "add", "version": 1, "group": "administrators", "name": [login]},
    {"api": "SYNO.Core.Service", "method": "control", "version": 1, "service": [{"service_id": "synoagentregisterd", "action": "stop"}]},
    {"api": "SYNO.Core.User", "method": "set", "version": 1, "expired": "now", "name": "admin"},
]
r = call({"api": "SYNO.Entry.Request", "method": "request", "version": 1, "stopwhenerror": "false", "compound": json.dumps(steps)})
for s in r.get("data", {}).get("result", []):
    print(f"  {s['api']}.{s['method']}: {'ok' if s.get('success') else 'ECHEC ' + json.dumps(s.get('error'))}")
if not r.get("success") or r.get("data", {}).get("has_fail"):
    sys.exit(f"{ip} : échec de la configuration initiale")
print(f"{ip} : {name} configuré, compte {login} créé")
