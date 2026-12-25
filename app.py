# SECTION: Entry file    VERSION: 1.0
# Mangalam Production Monitor V4A - thin start-up file.
# `python app.py` starts the server (waitress) exactly as before. All code lives in core.py and sections/*.py
# (see SECTIONS.md). Tests and tools can still `import app as A` and use A.app, A.init_database, etc.
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import core
from core import app   # noqa: F401  (Flask app object lives in core.py)

# Explicit load order. A section may only use names from core at import time;
# names from other sections are linked after everything is loaded (see NEEDS_FROM in each file).
SECTION_ORDER = [
    "auth", "roster", "mpin", "users", "dashboard", "batches", "qc", "handover",
    "areas", "column", "flaker", "clog",
    "suggestions", "overtime",
    "admin", "masterlists", "e1", "bmr", "reports", "audit_view", "health_backup", "static_pages",
    "hr_org", "hr_attendance", "hr_leave", "hr_comms", "hr_dashboard", "hr", "startup",
]

MODULES = {"core": core}
for _name in SECTION_ORDER:
    MODULES[_name] = importlib.import_module("sections." + _name)

# Link names that one section uses from another (functions look names up when called, so this is safe).
for _m in MODULES.values():
    for _src, _names in getattr(_m, "NEEDS_FROM", {}).items():
        for _n in _names:
            setattr(_m, _n, getattr(MODULES[_src], _n))

# Re-export everything so `import app as A` keeps working for tests and tools.
for _m in MODULES.values():
    for _k, _v in list(vars(_m).items()):
        if not _k.startswith("__") and _k not in ("SECTION", "VERSION", "NEEDS_FROM"):
            globals().setdefault(_k, _v)

SECTION_VERSIONS = {k: getattr(m, "VERSION", "?") for k, m in MODULES.items()}

with app.app_context():
    MODULES["startup"].init_database()

if __name__ == "__main__":
    from waitress import serve
    host = os.getenv("APP_HOST", "0.0.0.0")   # 0.0.0.0 = reachable from other PCs on the LAN
    port = int(os.getenv("APP_PORT", "5000"))
    print("Mangalam Production Monitor running on http://%s:%s  (LAN users: http://<this-PC-IP>:%s)" % (host, port, port))
    serve(app, host=host, port=port, threads=16)
