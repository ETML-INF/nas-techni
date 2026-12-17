"""Petit client de l'API web DSM (connexion par compte admin)."""
import json, urllib.request, urllib.parse, http.cookiejar

class NAS:
    def __init__(self, ip, login="techadmin", pwfile="admin_password.txt", port=5000):
        self.ip, self.base = ip, f"http://{ip}:{port}/webapi/entry.cgi"
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        pw = open(pwfile).read().strip()
        # session "webui" obligatoire : DSM 7.2+ refuse (erreur 105) les opérations sensibles
        # (création d'utilisateur...) depuis une session API ordinaire.
        r = self._post({"api": "SYNO.API.Auth", "version": 7, "method": "login", "session": "webui", "account": login,
                        "passwd": pw, "format": "cookie", "enable_syno_token": "yes"}, tok="")
        if not r.get("success"): raise RuntimeError(f"{ip}: connexion refusée {r.get('error')}")
        self.tok = r["data"].get("synotoken", "")
    def _post(self, params, tok=None, timeout=120):
        p = {k: (json.dumps(v) if isinstance(v, (list, dict, bool)) else v) for k, v in params.items()}
        req = urllib.request.Request(self.base, data=urllib.parse.urlencode(p).encode(),
                                     headers={"X-SYNO-TOKEN": self.tok if tok is None else tok})
        return json.loads(self.op.open(req, timeout=timeout).read().decode())
    def call(self, api, method, version=1, timeout=120, **params):
        return self._post({"api": api, "method": method, "version": version, **params}, timeout=timeout)
