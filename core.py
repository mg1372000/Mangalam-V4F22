# SECTION: Core
# VERSION: 1.2
# OWNS: Flask app object, .env/config, db(), time and number helpers, audit(), config cache, permission/session helpers, alerts helpers. Every other section imports from here.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Core'
VERSION = '1.2'

import base64
import hashlib
import io
import json
import os
import re
import secrets
import time
import threading
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo
import pdefs
import psycopg
from psycopg_pool import ConnectionPool
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory, g, Response
from werkzeug.security import generate_password_hash, check_password_hash
from flask.testing import FlaskClient


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'areas': ['refresh_area_alerts'],
}

"""
Mangalam Production Monitor - V3 (processes, Column, Flaker, Suggestions, Overtime)
Flask API + PostgreSQL. Serves the web page and stores all data centrally,
so every PC / browser (Chrome, Edge) on the LAN sees the same records.
All rules (roles, numbering, QC, release, alerts, yield) are enforced here on the server.
"""

import base64

import io

import json

import os

import re

import secrets

import time

from datetime import datetime, timedelta, timezone

from decimal import Decimal

from zoneinfo import ZoneInfo

import pdefs

import psycopg

from psycopg.errors import UniqueViolation

from psycopg.rows import dict_row

from dotenv import load_dotenv

from flask import Flask, jsonify, request, send_from_directory, g, Response

from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ENV_PATH = os.path.join(BASE_DIR, ".env")

load_dotenv(ENV_PATH)

IST = ZoneInfo("Asia/Kolkata")

from flask.testing import FlaskClient

class TabClient(FlaskClient):
    """Test client that behaves like one browser tab: keeps its own session token."""
    token = None
    def open(self, *a, **kw):
        h = dict(kw.pop("headers", None) or {})
        if self.token:
            h["X-Session"] = self.token
        resp = super().open(*a, headers=h, **kw)
        path = a[0] if a and isinstance(a[0], str) else ""
        if path.endswith("/api/login") and resp.status_code == 200:
            self.token = (resp.get_json() or {}).get("token")
        elif path.endswith("/api/logout"):
            self.token = None
        return resp

PAGE_FILE = "index.html"

def _secret_key():
    key = os.getenv("SECRET_KEY")
    if key:
        return key
    key = secrets.token_hex(32)
    try:  # keep the same key across restarts so users are not logged out
        with open(ENV_PATH, "a", encoding="utf-8") as f:
            f.write(("\n" if os.path.exists(ENV_PATH) and os.path.getsize(ENV_PATH) else "") + "SECRET_KEY=" + key + "\n")
    except OSError:
        pass
    return key

app = Flask(__name__, static_folder="static")

app.test_client_class = TabClient

app.config.update(
    SECRET_KEY=_secret_key(),
    MAX_CONTENT_LENGTH=9 * 1024 * 1024,   # suggestion attachments are sent as base64 JSON (file limit is 5 MB)
)

DEFAULT_CFG = {
    "product": "Isobornyl Acetate", "bmrNo": "BMR/CAM/22-01", "prefix": "IBA/II",
    "reactors": "R-401H,R-401I,R-401J,R-401K,R-401L,R-401M", "mReactor": "R-401M",
    "tanks": "T-401F,T-402F", "catalysts": "Tulsion T66,Indion 142,Indion 140",
    "minBatch": 8000, "maxBatch": 14500, "mMax": 9000, "tempMin": 35, "tempMax": 55,
    "qcFirst": 4, "qcRepeat": 4, "settle": 1, "iba": 55, "ratioMin": 1.3, "ratioMax": 1.5,
    "yieldMin": 110, "yieldMax": 144, "mwAA": 60.05, "mwTC": 136.23, "tankCal": 712,
    "density": 0.98, "sessionMin": 15,
    # ---- Stage 1 additions
    "arRegex": r"^INP/\d{4}/\d{3}$",           # A.R. number pattern (warning only when it does not match)
    "totalTol": 0.5,                            # component total must be 100 +/- this, else a written reason
    "readingInterval": 0,                       # minutes between temperature readings; 0 = overdue alert off
    "qcComps": "Acid,Xylene,Low Boilers,Tricyclene,Camphene,IFA,IBA,High Boilers",
    "reactorStatuses": "Available,Running,Hold,Breakdown,Maintenance",
    "releaseConditions": "verified,finalqc",    # any of: verified, finalqc, yield
    "verifyNeedsFinalQc": 0,                    # 1 = supervisor can verify only after Final QC is approved
    "arPrefix": "INP",                          # A.R. numbers are suggested as PREFIX/MMYY/NNN (last entered + 1)
    "defFreshPurity": 99, "defRecPurity": 0, "defRecTC": 0, "defCamPurity": 97,   # starting purity values on a new batch (operator can edit)
    "consumptionPlan": '{"Fresh Acetic Acid":[1000,3000],"Recovered Acetic Acid":[3000,5500],"Pure Camphene":[4000,6000],"Top-up Camphene":null,"Catalyst":null}',
    "pLabel": "", "pUnit": "", "pMin": 0, "pMax": 0,              # second reading parameter (vacuum / pressure); off when pMax = 0
    "specComp": "IBA", "specMode": "min", "specLimit": 55,        # critical control point (Esterification keeps using 'iba' and the ratio)
    "topup": "Not approved in supplied BMR. QA-approved formula required.",
    "steps": ("1. Clean reactor and update status label.\n2. Charge fresh acetic acid (1,000–3,000 kg).\n"
              "3. Charge recovered acetic acid (3,000–5,500 kg).\n"
              "4. Charge pure camphene (4,000–6,000 kg); maintain 45 ± 10 °C.\n5. Charge suitable catalyst.\n"
              "6. Continue reaction at 45 ± 10 °C and record temperature.\n"
              "7. Sample after 4 hours; QC checks IBA and AA/T+C.\n"
              "8. If out of spec, continue and resample every 4 hours.\n"
              "9. Top up camphene only as per approved calculation.\n"
              "10. Stop agitator and settle for 1 hour.\n11. Transfer through SS mesh filter to T-401F/T-402F."),
    "checklist": ("Bottom isolation and transfer valve shut.\nReactor surrounding area clean.\n"
                  "CW, CHW and steam available.\nCatalyst available."),
}

NUM_KEYS = {k for k, v in DEFAULT_CFG.items() if isinstance(v, (int, float))}

TEXT_KEYS = set(DEFAULT_CFG) - NUM_KEYS

LONG_TEXT = {"topup", "steps", "checklist", "consumptionPlan"}

OPTIONAL_TEXT = LONG_TEXT | {"pLabel", "pUnit", "mReactor", "tanks", "catalysts"}

PROC_NAMES = pdefs.PROC_NAMES

AREAS = pdefs.AREAS

ALL_ACCESS = PROC_NAMES + AREAS

GLOBAL_KEYS = pdefs.GLOBAL_KEYS

PROCESS = "Esterification"

CONS_ITEMS = ["Fresh Acetic Acid", "Recovered Acetic Acid", "Pure Camphene", "Top-up Camphene", "Catalyst"]

RECENT_PER_PROCESS = 6                              # batches kept on screen per process (active ones are always shown)

FULLSET = ("Running", "Hold", "Completed", "Verified")

RELEASE_OPTIONS = {"verified", "finalqc", "yield"}

# Role groups. Admin may do everything.
PROD = {"operator", "supervisor", "admin"}          # production side

SUP = {"supervisor", "admin"}                       # Production Supervisor

QCOP = {"qc", "qc_supervisor", "admin"}             # QC Operator and above

QCSUP = {"qc_supervisor", "admin"}                  # QC Supervisor

ROLES = {"admin", "hr", "employee", "operator", "supervisor", "qc", "qc_supervisor", "manager", "qa"}

MAT_TYPES = {"Receipt", "Issue", "Consumption", "Return", "Adjustment (+)", "Adjustment (−)"}

SAMPLE_TYPES = ("In-process", "Final", "Feed")

ACTIVE = ("Running", "Hold", "Completed")           # a batch in these statuses occupies its reactor

POOL_STATUS = ("Completed", "Verified", "Released")  # Saponification batches whose material may be taken into R-601

# (frontend key, column, kind). End time is set only by the Complete action.
BATCH_MAP = [
    ("reactor", "reactor", "txt"), ("batchSize", "batch_size", "num"), ("operator", "operator", "txt"),
    ("shift", "shift", "txt"), ("startAt", "start_at", "ts"), ("lotRef", "lot_ref", "txt"),
    ("freshAA", "fresh_aa", "num"), ("freshPurity", "fresh_purity", "num"), ("recAA", "rec_aa", "num"),
    ("recPurity", "rec_purity", "num"), ("recTC", "rec_tc", "num"), ("camphene", "camphene", "num"),
    ("camPurity", "cam_purity", "num"), ("catalyst", "catalyst", "txt"), ("catQty", "cat_qty", "num"),
    ("topup", "topup", "num"), ("reactionStart", "reaction_start", "ts"), ("reactionEnd", "reaction_end", "ts"),
    ("settleStart", "settle_start", "ts"), ("settleEnd", "settle_end", "ts"),
    ("tank", "tank", "txt"), ("initialLevel", "initial_level", "numnull"), ("finalLevel", "final_level", "numnull"),
    ("remarks", "remarks", "txt"), ("finalQty", "final_qty", "numnull"),
]

class ApiError(Exception):
    def __init__(self, msg, code=400, extra=None):
        super().__init__(msg)
        self.msg, self.code, self.extra = msg, code, extra

@app.errorhandler(ApiError)
def _api_error(e):
    body = {"error": e.msg}
    if e.extra:
        body.update(e.extra)
    return jsonify(body), e.code

@app.errorhandler(Exception)
def _unhandled(e):
    if hasattr(e, "code") and isinstance(getattr(e, "code"), int) and e.code < 500:  # HTTP errors (404 etc.)
        return jsonify({"error": getattr(e, "description", "Request error")}), e.code
    app.logger.exception("Unhandled error")
    return jsonify({"error": "Server error. See server log."}), 500

_DB_POOL = None
_DB_POOL_LOCK = threading.Lock()

def db_direct():
    """A new connection outside the pool: for a second transaction opened while the caller already holds one."""
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"), port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "mangalam_production"), user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD"), row_factory=dict_row,
        options="-c timezone=Asia/Kolkata",
    )

def db():
    """Return a pooled connection context in normal operation; preserve direct connections when pooling is disabled."""
    global _DB_POOL
    if os.getenv("DB_POOL_ENABLED", "1").strip().lower() in ("0", "false", "no", "off"):
        return db_direct()
    if _DB_POOL is None:
        with _DB_POOL_LOCK:
            if _DB_POOL is None:
                min_size = max(1, int(os.getenv("DB_POOL_MIN_SIZE", "1")))
                max_size = max(min_size, int(os.getenv("DB_POOL_MAX_SIZE", "10")))
                _DB_POOL = ConnectionPool(
                    conninfo="",
                    min_size=min_size,
                    max_size=max_size,
                    timeout=float(os.getenv("DB_POOL_TIMEOUT", "10")),
                    kwargs={
                        "host": os.getenv("DB_HOST", "localhost"),
                        "port": os.getenv("DB_PORT", "5432"),
                        "dbname": os.getenv("DB_NAME", "mangalam_production"),
                        "user": os.getenv("DB_USER", "postgres"),
                        "password": os.getenv("DB_PASSWORD"),
                        "row_factory": dict_row,
                        "options": "-c timezone=Asia/Kolkata",
                    },
                    check=ConnectionPool.check_connection,   # replace connections lost after a database restart
                    open=True,
                )
    return _DB_POOL.connection()

def num(v):
    return float(v) if isinstance(v, Decimal) else v

def parse_ts(v):
    """Browser local string (IST) -> aware datetime; '' / None -> None."""
    if v in (None, ""):
        return None
    try:
        d = datetime.fromisoformat(str(v))
    except ValueError:
        raise ApiError("Invalid date/time value: %s" % v)
    return d.replace(tzinfo=IST) if d.tzinfo is None else d

def out_local(d):
    return d.astimezone(IST).strftime("%Y-%m-%dT%H:%M") if d else ""

def out_iso(d):
    return d.astimezone(IST).isoformat() if d else None

def now_ist():
    return datetime.now(IST)

def to_num(v, label, allow_null=False, minimum=None):
    if v in (None, ""):
        if allow_null:
            return None
        return 0.0
    try:
        n = float(v)
    except (TypeError, ValueError):
        raise ApiError("%s must be a number." % label)
    if n != n or n in (float("inf"), float("-inf")):
        raise ApiError("%s must be a number." % label)
    if minimum is not None and n < minimum:
        raise ApiError("%s must be at least %s." % (label, minimum))
    return n

def audit(cur, action, detail="", user=None, role=None):
    u = g.get("user") or {}
    cur.execute(
        "INSERT INTO audit_log (user_id, role, action, detail) VALUES (%s,%s,%s,%s)",
        (user or u.get("id") or "-", role or u.get("role") or "-", action, (detail or "")[:4000]),
    )

_CFG = {"t": 0.0, "v": None}

_USERS = {}

_ALERT_T = [0.0]

def cache_clear():
    _CFG["v"] = None
    _USERS.clear()

def pkey(process, k):
    """Settings are stored in app_settings. Esterification and the shared keys keep their plain name (as in Update 2);
    the other processes use CODE.key, e.g. ISO.tempMin."""
    return k if process == PROCESS or k in GLOBAL_KEYS else pdefs.PROC_CODE[process] + "." + k

def base_cfg(process):
    d = dict(DEFAULT_CFG)
    if process != PROCESS:
        d.update(pdefs.PROC_OVR[process])
    return d

def _convert(k, v, cur):
    if k in NUM_KEYS:
        try:
            return float(v) if "." in v else int(v)
        except ValueError:
            return cur
    return v

def get_all_cfg(cur):
    if _CFG["v"] is not None and time.time() - _CFG["t"] < 5:
        return {p: dict(c) for p, c in _CFG["v"].items()}
    cur.execute("SELECT key, value FROM app_settings")
    rows = cur.fetchall()
    out = {}
    for p in PROC_NAMES:
        cfg = base_cfg(p)
        for r in rows:
            for k in cfg:
                if pkey(p, k) == r["key"]:
                    cfg[k] = _convert(k, r["value"], cfg[k])
        out[p] = cfg
    _CFG["v"], _CFG["t"] = out, time.time()
    return {p: dict(c) for p, c in out.items()}

def get_cfg(cur, process=PROCESS):
    if process not in PROC_NAMES:
        raise ApiError("Unknown process.")
    return get_all_cfg(cur)[process]

def process_of_reactor(cfgs, reactor):
    for p in PROC_NAMES:
        if reactor in csv_list(cfgs[p], "reactors"):
            return p
    return None

def csv_list(cfg, k):
    return [s.strip() for s in str(cfg.get(k, "")).split(",") if s.strip()]

def require(roles=None):
    u = g.get("user")
    if not u:
        raise ApiError("Please sign in.", 401)
    if roles and u["role"] not in roles:
        raise ApiError("Not permitted for your role.", 403)
    return u

def allowed_procs(u):
    """Operators may be limited to some processes by Admin (empty = all). Everyone else sees all processes."""
    if u["role"] == "operator" and u.get("procs"):
        return [p for p in u["procs"] if p in PROC_NAMES]
    return list(PROC_NAMES)

def allowed_areas(u):
    """Column and Flaker follow the same Admin 'process access' list (empty = all)."""
    if u["role"] == "operator" and u.get("procs"):
        return [p for p in u["procs"] if p in AREAS]
    return list(AREAS)

def check_area(u, area):
    if area not in AREAS:
        raise ApiError("Unknown area.")
    if area not in allowed_areas(u):
        raise ApiError("You are not assigned to %s. Ask Admin." % area, 403)

def check_proc(u, process):
    if process not in allowed_procs(u):
        raise ApiError("You are not assigned to %s. Ask Admin." % process, 403)

def pw_ok(p):
    return isinstance(p, str) and len(p) >= 8 and any(c.isalpha() for c in p) and any(c.isdigit() for c in p)

MPIN_MAX_FAILS = 5
MPIN_LOCK_MINUTES = (5, 30, 1440)

def mpin_signer_allowed(cur, signer):
    """Legacy roster policy retained for MPIN quick-switch eligibility."""
    role = signer["role"]
    if role in {"admin", "supervisor", "qc_supervisor"}:
        return True
    if role == "operator":
        return signer["id"] in roster_ids(cur, "prod")
    if role == "qc":
        return signer["id"] in roster_ids(cur, "qc")
    return False


def mpin_device_token_for_login():
    """Return the persistent, HttpOnly browser token and its server-side hash."""
    token = request.cookies.get("mpm_device", "")
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token):
        token = secrets.token_urlsafe(32)
    return token, hashlib.sha256(token.encode("utf-8")).hexdigest()


def current_mpin_device_hash():
    """Identify this browser without exposing its random cookie value in the database."""
    token = request.cookies.get("mpm_device", "")
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token):
        return None
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def mpin_grace_minutes(cur):
    cur.execute("SELECT value FROM app_settings WHERE key='mpin.grace_minutes'")
    row = cur.fetchone()
    try:
        return max(0, min(60, int(row["value"]))) if row else 10
    except (TypeError, ValueError, KeyError):
        return 10


def activate_mpin_device_grant(cur, uid, device_hash):
    if not device_hash:
        return
    cur.execute(
        "INSERT INTO mpin_device_grants (device_hash,user_id,activated_at,expires_at) "
        "VALUES (%s,%s,now(),NULL) ON CONFLICT (device_hash,user_id) "
        "DO UPDATE SET activated_at=now(), expires_at=NULL",
        (device_hash, uid),
    )


def _finalize_stale_mpin_grants(cur, device_hash):
    """Convert abandoned active grants into the configured post-session grace window."""
    if not device_hash:
        return
    session_min = max(1.0, float(get_cfg(cur)["sessionMin"]))
    grace = mpin_grace_minutes(cur)
    now = datetime.now(timezone.utc)
    cur.execute(
        "SELECT user_id, activated_at FROM mpin_device_grants "
        "WHERE device_hash=%s AND expires_at IS NULL",
        (device_hash,),
    )
    grants = cur.fetchall()
    for grant in grants:
        cur.execute(
            "SELECT max(last_seen) AS seen FROM app_sessions WHERE uid=%s AND device_hash=%s",
            (grant["user_id"], device_hash),
        )
        seen = cur.fetchone()["seen"]
        if seen and seen > now - timedelta(minutes=session_min):
            continue
        anchor = seen or grant["activated_at"]
        expires = anchor + timedelta(minutes=session_min + grace)
        if expires > now:
            cur.execute(
                "UPDATE mpin_device_grants SET expires_at=%s WHERE device_hash=%s AND user_id=%s AND expires_at IS NULL",
                (expires, device_hash, grant["user_id"]),
            )
        else:
            cur.execute(
                "DELETE FROM mpin_device_grants WHERE device_hash=%s AND user_id=%s AND expires_at IS NULL",
                (device_hash, grant["user_id"]),
            )


def _close_mpin_device_grant(cur, uid, device_hash, token, expired=False, last_seen=None):
    if not device_hash:
        return
    session_min = max(1.0, float(get_cfg(cur)["sessionMin"]))
    cur.execute(
        "SELECT 1 FROM app_sessions WHERE uid=%s AND device_hash=%s AND token<>%s "
        "AND last_seen > now() - (%s * interval '1 minute') LIMIT 1",
        (uid, device_hash, token, session_min),
    )
    if cur.fetchone():
        return
    grace = mpin_grace_minutes(cur)
    now = datetime.now(timezone.utc)
    if expired:
        anchor = last_seen or now
        expires = anchor + timedelta(minutes=session_min + grace)
    else:
        expires = now + timedelta(minutes=grace)
    if grace > 0 and expires > now:
        cur.execute(
            "UPDATE mpin_device_grants SET expires_at=%s WHERE device_hash=%s AND user_id=%s",
            (expires, device_hash, uid),
        )
    else:
        cur.execute(
            "DELETE FROM mpin_device_grants WHERE device_hash=%s AND user_id=%s",
            (device_hash, uid),
        )


def mpin_signer_ids_for_device(cur, current_uid):
    """Current account plus users recently authenticated on this same browser."""
    device_hash = current_mpin_device_hash()
    allowed = {str(current_uid)}
    if not device_hash:
        return allowed
    _finalize_stale_mpin_grants(cur, device_hash)
    cur.execute(
        "DELETE FROM mpin_device_grants WHERE device_hash=%s AND expires_at IS NOT NULL AND expires_at <= now()",
        (device_hash,),
    )
    cur.execute(
        "SELECT user_id FROM mpin_device_grants WHERE device_hash=%s "
        "AND (expires_at IS NULL OR expires_at > now())",
        (device_hash,),
    )
    allowed.update(str(row["user_id"]) for row in cur.fetchall())
    return allowed

def verify_mpin(cur, uid, secret, attempted_by=None, allow_legacy_upgrade=False):
    """Verify the signer's MPIN; failed attempts and lockouts belong to the authenticated actor."""
    actor_id = str(attempted_by or (g.get("user") or {}).get("id") or uid)
    secret = str(secret or "")
    cur.execute("SELECT id, role, active, emp_name, mpin_hash, mpin_lock_until, mpin_version FROM app_users WHERE id=%s", (uid,))
    signer = cur.fetchone()
    if not signer or not signer["active"]:
        raise ApiError("Signature failed: that user does not exist or is disabled.", 403)
    if not signer["mpin_hash"]:
        raise ApiError("MPIN_NOT_SET: %s has not set an MPIN yet (Profile → MPIN)." % uid, 403)
    version = int(signer.get("mpin_version") or 4)
    if version < 6 and not allow_legacy_upgrade:
        raise ApiError("MPIN_UPGRADE_REQUIRED: set a new 6-digit MPIN in Profile before signing.", 403)
    legacy_upgrade = version < 6 and allow_legacy_upgrade
    valid_format = bool(re.fullmatch(r"\d{4}" if legacy_upgrade else r"\d{6}", secret))
    if not valid_format:
        raise ApiError("Enter the %s-digit MPIN." % (4 if legacy_upgrade else 6), 403)

    wrong = False
    with db_direct() as c2:   # never wait on the pool while holding a pooled connection
        k = c2.cursor()
        k.execute("SELECT mpin_fails, mpin_lock_level, mpin_lock_until, role FROM app_users WHERE id=%s AND active FOR UPDATE", (actor_id,))
        actor = k.fetchone()
        if not actor:
            raise ApiError("Your account is unavailable. Sign in again.", 403)
        now = datetime.now(timezone.utc)
        if actor["mpin_lock_until"] and actor["mpin_lock_until"] > now:
            mins = int((actor["mpin_lock_until"] - now).total_seconds() // 60) + 1
            raise ApiError("MPIN entry is locked for your account. Try again in %d min." % mins, 423)
        if not check_password_hash(signer["mpin_hash"], secret):
            wrong = True
            fails = int(actor["mpin_fails"] or 0) + 1
            if fails >= MPIN_MAX_FAILS:
                level = min(int(actor["mpin_lock_level"] or 0) + 1, 3)
                minutes = MPIN_LOCK_MINUTES[level - 1]
                k.execute("UPDATE app_users SET mpin_fails=0, mpin_lock_level=%s, mpin_lock_until=now() + (%s * interval '1 minute') WHERE id=%s",
                          (level, minutes, actor_id))
                audit(k, "MPIN LOCKED", "Account %s locked for %d minutes after five failed MPIN entries." % (actor_id, minutes), user=actor_id, role=actor["role"])
                k.execute("INSERT INTO alerts (kind,severity,message,roles,raised_by) VALUES ('mpin_lockout','critical',%s,'admin',%s)",
                          ("%s was locked for %d minutes after five failed MPIN entries." % (actor_id, minutes), actor_id))
            else:
                k.execute("UPDATE app_users SET mpin_fails=%s WHERE id=%s", (fails, actor_id))
                audit(k, "MPIN FAILED", "Failed MPIN entry while attempting to sign as %s." % uid, user=actor_id, role=actor["role"])
        else:
            k.execute("UPDATE app_users SET mpin_fails=0 WHERE id=%s", (actor_id,))
    if wrong:
        raise ApiError("Signature failed: wrong MPIN.", 403)
    return signer

def sign(cur, u, b, roles=None):
    """Electronic signature using the signer's six-digit MPIN; failed attempts are charged to the logged-in actor."""
    sid = str(b.get("signerId") or "").strip() or u["id"]
    cur.execute("SELECT id, role FROM app_users WHERE id=%s AND active", (sid,))
    candidate = cur.fetchone()
    if not candidate or sid not in mpin_signer_ids_for_device(cur, u["id"]):
        raise ApiError("This person has not authenticated on this browser, or their MPIN signing window has expired.", 403)
    r = verify_mpin(cur, sid, b.get("password"), attempted_by=u["id"])
    if roles and r["role"] not in roles and r["role"] != "admin":
        raise ApiError("%s (%s) is not allowed to sign this action." % (sid, r["role"]), 403)
    out = dict(u, id=r["id"], role=r["role"], name=r["emp_name"] or r["id"], enteredBy=u["id"])
    if sid != u["id"]:
        audit(cur, "SIGNED ON BEHALF", "%s signed with their own MPIN; entered by %s" % (sid, u["id"]))
    return out

def req_seen(cur, rid, no, operation):
    """Recognise retries only within the same user, batch and entry operation.

    Drafts expire after 7 days, so IDs are retained for 30 days (including a
    generous retry grace period). Cleanup runs transactionally with the next
    add-entry request; the indexed delete is bounded to expired rows.
    """
    rid = str(rid or "").strip()[:80]
    if not rid:
        return False
    u = g.get("user") or {}
    uid = str(u.get("id") or "")
    op = str(operation or "").strip()[:40]
    if not op:
        raise ApiError("Invalid request operation.", 400)
    cur.execute("DELETE FROM request_ids WHERE created_at < now() - interval '30 days'")
    cur.execute(
        "INSERT INTO request_ids (req_id, batch_no, user_id, operation) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
        (rid, no, uid, op),
    )
    if cur.rowcount:
        return False
    cur.execute("SELECT batch_no, user_id, operation FROM request_ids WHERE req_id=%s", (rid,))
    r = cur.fetchone()
    if not r:
        raise ApiError("Request ID could not be verified; retry with a new request ID.", 409)
    if r["batch_no"] != no:
        raise ApiError("Request ID already used for another batch.", 409)
    if (r.get("user_id") or "") != uid:
        raise ApiError("Request ID already used by another user.", 409)
    if (r.get("operation") or "legacy") != op:
        raise ApiError("Request ID already used for another entry operation.", 409)
    return True

def shift_of(d):
    h = d.astimezone(IST).hour
    return "A" if 7 <= h < 15 else ("B" if 15 <= h < 23 else "C")

def next_shift(s):
    return {"A": "B", "B": "C", "C": "A"}[s]

def raise_alert(cur, kind, message, roles, batch_no=None, reactor=None, ref_id=None, severity="warning", by="system"):
    cur.execute("SELECT 1 FROM alerts WHERE status='Open' AND kind=%s AND COALESCE(batch_no,'')=%s AND COALESCE(ref_id,0)=%s",
                (kind, batch_no or "", ref_id or 0))
    if cur.fetchone():
        return False
    cur.execute("INSERT INTO alerts (kind,severity,batch_no,reactor,ref_id,message,roles,raised_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", (kind, severity, batch_no, reactor, ref_id, message, roles, by))
    return True

def auto_close(cur, kind, batch_no=None, ref_id=None, note="Cleared automatically"):
    q = "UPDATE alerts SET status='Closed', closed_by='system', closed_at=now(), close_note=%s WHERE status='Open' AND kind=%s"
    p = [note, kind]
    if batch_no is not None:
        q += " AND batch_no=%s"
        p.append(batch_no)
    if ref_id is not None:
        q += " AND ref_id=%s"
        p.append(ref_id)
    cur.execute(q, p)

def refresh_alerts(cur, cfg=None):
    """Time-based alerts: sample due (counted from reaction start) and reading overdue, using each process's own settings."""
    now = now_ist()
    cfgs = get_all_cfg(cur)
    cur.execute("SELECT batch_no, reactor, process, start_at, reaction_start FROM batches WHERE status='Running'")
    batches = cur.fetchall()
    sample_nos = [b["batch_no"] for b in batches if b["reaction_start"]]
    reading_nos = [b["batch_no"] for b in batches
                   if float(cfgs[b["process"]]["readingInterval"] or 0) > 0]
    latest_samples, latest_readings = {}, {}
    if sample_nos:
        cur.execute("SELECT DISTINCT ON (batch_no) batch_no, sent_at, status, meets FROM samples "
                    "WHERE batch_no = ANY(%s) ORDER BY batch_no, COALESCE(sent_at, created_at) DESC, id DESC",
                    (sample_nos,))
        latest_samples = {r["batch_no"]: r for r in cur.fetchall()}
    if reading_nos:
        cur.execute("SELECT batch_no, max(at) AS m FROM temperature_readings "
                    "WHERE batch_no = ANY(%s) GROUP BY batch_no", (reading_nos,))
        latest_readings = {r["batch_no"]: r["m"] for r in cur.fetchall()}
    for b in batches:
        cfg = cfgs[b["process"]]
        base = b["reaction_start"]
        last = latest_samples.get(b["batch_no"])
        if base:
            if last and last["status"] == "Approved" and last["meets"]:
                due_at = None  # last sample approved and within limits: no further sample needed
            elif last and last["sent_at"]:
                due_at = last["sent_at"] + timedelta(hours=float(cfg["qcRepeat"])) if float(cfg["qcRepeat"]) > 0 else None
            else:
                due_at = base + timedelta(hours=float(cfg["qcFirst"]))
            if due_at and now >= due_at:
                raise_alert(cur, "sample_due", "%s (%s): QC sample is due (was due %s)." %
                            (b["batch_no"], b["reactor"], due_at.astimezone(IST).strftime("%d/%m/%Y %H:%M")),
                            "operator,supervisor", b["batch_no"], b["reactor"])
        iv = float(cfg["readingInterval"] or 0)
        if iv > 0:
            m = latest_readings.get(b["batch_no"]) or b["start_at"]
            if m and now >= m + timedelta(minutes=iv):
                raise_alert(cur, "reading_overdue", "%s (%s): reading overdue (every %g min)." %
                            (b["batch_no"], b["reactor"], iv), "operator,supervisor", b["batch_no"], b["reactor"])
    refresh_area_alerts(cur)

def maybe_refresh_alerts(cur, cfg, force=False):
    if force or time.time() - _ALERT_T[0] > 15:
        _ALERT_T[0] = time.time()
        refresh_alerts(cur)

def alert_out(r):
    return {"id": r["id"], "kind": r["kind"], "severity": r["severity"], "batch": r["batch_no"] or "",
            "reactor": r["reactor"] or "", "message": r["message"], "roles": r["roles"] or "",
            "raisedAt": out_iso(r["raised_at"]), "status": r["status"], "closedBy": r["closed_by"],
            "closedAt": out_iso(r["closed_at"]), "closeNote": r["close_note"] or ""}

# Every browser tab holds its own session token (sessionStorage) and sends it in the X-Session header,
# so two users can be signed in at the same time in two tabs of one browser. Tokens live in app_sessions.
_SESS = {}   # token -> [uid, last_seen (epoch), last_db_write (epoch)]

def _drop_token(token, preserve_mpin_grace=False, expired=False):
    _SESS.pop(token, None)
    try:
        with db() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT uid, device_hash, last_seen FROM app_sessions WHERE token=%s FOR UPDATE",
                (token,),
            )
            row = cur.fetchone()
            if row:
                if preserve_mpin_grace:
                    _close_mpin_device_grant(
                        cur, row["uid"], row["device_hash"], token,
                        expired=expired, last_seen=row["last_seen"],
                    )
                cur.execute("DELETE FROM app_sessions WHERE token=%s", (token,))
    except Exception:
        app.logger.exception("could not delete session")

def revoke_user_sessions(cur, uid):
    """Sign a user out everywhere and revoke their browser-scoped MPIN grants."""
    cur.execute("DELETE FROM app_sessions WHERE uid=%s", (uid,))
    cur.execute("DELETE FROM mpin_device_grants WHERE user_id=%s", (uid,))
    for t in [t for t, v in _SESS.items() if v[0] == uid]:
        _SESS.pop(t, None)
    _USERS.pop(uid, None)

def _session_uid(token, tmo):
    now = datetime.now(timezone.utc).timestamp()
    # The database is authoritative: never authorize from the process-local cache alone.
    # This lookup also closes the cross-process revocation race after the deleting
    # transaction commits. A request already authenticated before that commit may finish.
    with db() as conn:
        r = conn.execute(
            "SELECT uid, extract(epoch FROM last_seen) AS seen FROM app_sessions WHERE token=%s",
            (token,),
        ).fetchone()
    if not r:
        _SESS.pop(token, None)
        return None

    s_ = _SESS.get(token)
    if not s_ or s_[0] != r["uid"]:
        s_ = _SESS[token] = [r["uid"], float(r["seen"]), float(r["seen"])]
    else:
        # Another worker may have refreshed last_seen while this worker was idle.
        # Honour the newer database timestamp before applying the idle timeout.
        s_[1] = max(s_[1], float(r["seen"]))
    if now - s_[1] > tmo * 60:
        _drop_token(token, preserve_mpin_grace=True, expired=True)
        return None
    s_[1] = now
    if now - s_[2] > 60:
        s_[2] = now
        with db() as conn:
            conn.execute("UPDATE app_sessions SET last_seen=now() WHERE token=%s", (token,))
    return s_[0]

@app.before_request
def load_session_user():
    g.user = None
    g.token = None
    if not request.path.startswith("/api/"):
        return
    if request.method in ("POST", "PUT", "DELETE") and request.path != "/api/logout":
        if not request.is_json:
            raise ApiError("JSON request required.", 415)
    token = request.headers.get("X-Session", "")
    if not token or len(token) > 100:
        return
    now = datetime.now(timezone.utc).timestamp()
    tmo = _CFG_TMO[0]
    uid = _session_uid(token, tmo)
    if not uid:
        return
    hit = _USERS.get(uid)
    if hit and now - hit[0] < 5:
        u, tmo = hit[1], hit[2]
    else:
        with db() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, role, active, must_change, processes, view_only FROM app_users WHERE id=%s", (uid,))
            u = cur.fetchone()
            tmo = float(get_cfg(cur)["sessionMin"])
        _CFG_TMO[0] = tmo
        _USERS[uid] = (now, u, tmo)
    if not u or not u["active"]:
        _drop_token(token)
        return
    g.token = token
    g.user = {"id": u["id"], "role": u["role"], "mustChange": u["must_change"],
              "procs": [x for x in (u["processes"] or "").split(",") if x in ALL_ACCESS],
              "viewOnly": [x for x in (u["view_only"] or "").split(",") if x in ALL_ACCESS]}

    # Enforce first-login / reset password changes for every authenticated API route.
    # Read this flag from PostgreSQL on each request rather than the short-lived user
    # cache, so a password reset/change takes effect immediately in this process.
    with db() as conn:
        state = conn.execute("SELECT must_change FROM app_users WHERE id=%s", (uid,)).fetchone()
    must_change = bool(state and state["must_change"])
    g.user["mustChange"] = must_change
    if must_change:
        allowed = (
            (request.path == "/api/me" and request.method == "GET") or
            (request.path == "/api/change-password" and request.method == "POST") or
            (request.path == "/api/logout" and request.method == "POST")
        )
        if not allowed:
            raise ApiError(
                "You must change your password before using Mangalam.",
                403,
                {"code": "PASSWORD_CHANGE_REQUIRED"},
            )

_CFG_TMO = [15.0]

_VO_BATCH = re.compile(r"^/api/(?:batches|bmr/batch)/(.+)/(?:readings|yield|action|release|samples|entry|patch|sign-all|sign)$")

@app.before_request
def view_only_guard():
    """A user the Admin made 'view only' for a process (or Column / Flaker) can look at it but cannot change anything there."""
    u = g.get("user")
    if not u or not u.get("viewOnly") or request.method == "GET" or not request.path.startswith("/api/"):
        return
    path, proc = request.path, None
    b = request.get_json(silent=True) or {}
    if path.startswith("/api/clog/") and path != "/api/clog/column":
        proc = "Column"
    elif path.startswith("/api/area/column"):
        proc = "Column"
    elif path.startswith("/api/area/flaker"):
        proc = "Flaker"
    elif path == "/api/area/samples":
        proc = str(b.get("area") or "")
    elif path == "/api/batches" or path == "/api/drafts":
        proc = str(b.get("process") or (b.get("payload") or {}).get("process") or "")
    elif path.startswith("/api/drafts/"):
        with db() as conn:
            r = conn.execute("SELECT process FROM drafts WHERE id=%s", (path.split("/")[3],)).fetchone() if path.split("/")[3].isdigit() else None
        proc = (r or {}).get("process") or ""
    else:
        m = _VO_BATCH.match(path)
        if m:
            with db() as conn:
                r = conn.execute("SELECT process FROM batches WHERE batch_no=%s", (m.group(1),)).fetchone()
            proc = (r or {}).get("process") or ""
    if proc and proc in u["viewOnly"]:
        raise ApiError("You have view-only access to %s. Ask the Admin if you need to enter data." % proc, 403)

@app.after_request
def no_cache(resp):
    if request.method != "GET" and (request.path.startswith("/api/users") or request.path in ("/api/config", "/api/change-password")):
        cache_clear()
    if request.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp

PAGE_SIZES = (10, 15, 20)

def _limit(default=10):
    """Rows per page: only 10, 15 or 20 are accepted."""
    raw = request.args.get("limit")
    if raw in (None, ""):
        return default
    try:
        lim = int(raw)
    except ValueError:
        raise ApiError("Invalid page size.")
    if lim == 200 and request.args.get("export") == "1":      # CSV export button only
        return lim
    if lim not in PAGE_SIZES:
        raise ApiError("Page size must be 10, 15 or 20.")
    return lim

def _page_args():
    try:
        off = max(0, int(request.args.get("offset", 0)))
    except ValueError:
        raise ApiError("Invalid paging.")
    lim = _limit()
    q = "%" + request.args.get("q", "").strip().replace("%", "") + "%"
    return q, off, lim

def get_setting(cur, key, default=""):
    cur.execute("SELECT value FROM app_settings WHERE key=%s", (key,))
    r = cur.fetchone()
    return r["value"] if r else default

def set_setting(cur, key, val):
    cur.execute("INSERT INTO app_settings (key,value,updated_by) VALUES (%s,%s,%s) "
                "ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_by=EXCLUDED.updated_by, updated_at=now()",
                (key, val, (g.get("user") or {}).get("id", "system")))


# ---------------------------------------------------------------- Stage D1: shift roster (operators on duty) and permanent QC list
def roster_key(now=None):
    """Roster key of the running shift: date the shift STARTED + letter (night shift C after midnight belongs to the previous date)."""
    now = (now or now_ist()).astimezone(IST)
    s = shift_of(now)
    d = now.date() - timedelta(days=1) if (s == "C" and now.hour < 7) else now.date()
    return "%s|%s" % (d.isoformat(), s)

def roster_ids(cur, kind):
    """User IDs on the list. Empty list = nobody has been ticked yet (callers then show everybody allowed)."""
    key = roster_key() if kind == "prod" else "all"
    cur.execute("SELECT DISTINCT r.user_id FROM duty_roster r JOIN app_users a ON a.id=r.user_id AND a.active WHERE (r.kind=%s OR (%s='prod' AND r.kind LIKE 'prod:%%')) AND r.shift_key=%s ORDER BY r.user_id", (kind, kind, key))
    return [x["user_id"] for x in cur.fetchall()]
