"""Test helper: lets the older API tests (which sign with the account password) sign with the 6-digit MPIN.
Whenever a test client sends its own current password in a signature call, it is replaced by that user's MPIN
(set automatically on first use). Wrong values such as "bad" are left alone so that wrong-signature tests still test something."""
from flask.testing import FlaskClient
MP = "628419"
_orig = FlaskClient.open
EXCL = ("/api/login", "/api/change-password", "/api/mpin/set", "/api/users", "/api/quick-switch", "/api/reset-password", "/api/bmr/batch")
def _open(self, *a, **kw):
    url = a[0] if a else kw.get("path", "")
    js = kw.get("json")
    if url == "/api/login" and isinstance(js, dict):
        r = _orig(self, *a, **kw)
        if r.status_code == 200:
            self._pw, self._uid, self._mp = js.get("password"), js.get("id"), False
        return r
    if url == "/api/change-password" and isinstance(js, dict):
        r = _orig(self, *a, **kw)
        if r.status_code == 200:
            self._pw = js.get("new")
        return r
    if isinstance(js, dict) and getattr(self, "_pw", None) and not url.startswith(EXCL[1:3]) and not url.startswith("/api/users") and url not in EXCL:
        for k in ("password", "secret"):
            if js.get(k) is not None and js.get(k) == self._pw:
                if not getattr(self, "_mp", False):
                    self.post("/api/mpin/set", json={"password": self._pw, "mpin": MP})
                    self._mp = True
                js = dict(js); js[k] = MP; kw["json"] = js
    elif isinstance(js, dict) and url.startswith("/api/bmr/batch") and getattr(self, "_pw", None) and js.get("secret") == self._pw:
        if not getattr(self, "_mp", False):
            self.post("/api/mpin/set", json={"password": self._pw, "mpin": MP}); self._mp = True
        js = dict(js); js["secret"] = MP; kw["json"] = js
    return _orig(self, *a, **kw)
FlaskClient.open = _open
