# SECTION: Start-up
# VERSION: 1.0
# OWNS: Database initialisation: runs schema/*.sql in order, creates first users/settings, one-time legacy QC migration.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Start-up'
VERSION = '1.0'

import json
import os
from werkzeug.security import generate_password_hash, check_password_hash

from core import app
from core import (
    BASE_DIR,
    DEFAULT_CFG,
    audit,
    db,
    num)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'bmr': ['bmr_startup'],
    'clog': ['clog_startup'],
    'masterlists': ['migrate_names', 'doc_renames'],
}

LEGACY_STATUS = {"Approved": "Approved", "In QC": "Pending Approval", "Retest": "Rejected", "Rejected": "Rejected"}

def migrate_legacy_qc(cur):
    """Copy QC rows saved by the earlier stage into the new samples table (once)."""
    cur.execute("SELECT * FROM qc_results WHERE NOT migrated ORDER BY id")
    rows = cur.fetchall()
    for r in rows:
        comps = {"Acid": num(r["acid"]) or 0, "Low Boilers": num(r["low_boilers"]) or 0, "Tricyclene": num(r["tricyclene"]) or 0,
                 "Camphene": num(r["camphene"]) or 0, "IFA": num(r["iso_fenchone"]) or 0,
                 "IBA": num(r["iba_component"]) if r["iba_component"] is not None else num(r["iba"]),
                 "High Boilers": num(r["high_boilers"]) or 0, "Xylene": 0}
        ar = (r["ar_no"] or "").strip() or None
        if ar:
            cur.execute("SELECT 1 FROM samples WHERE ar_no=%s", (ar,))
            if cur.fetchone():
                ar = ar + " (legacy %s)" % r["id"]
        cur.execute("INSERT INTO samples (batch_no,sample_type,ar_no,sent_at,received_at,received_by,components,total,ratio,meets,status,"
                    "entered_by,entered_at,remarks,decided_by,decided_at,legacy_qc_id) "
                    "VALUES (%s,'In-process',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (r["batch_no"], ar, r["sample_at"], r["sample_at"], r["by_user"], json.dumps(comps), round(sum(comps.values()), 3),
                     r["ratio"], r["meets"], LEGACY_STATUS.get(r["status"], "Pending Approval"), r["by_user"], r["created_at"],
                     r["remarks"], r["by_user"] if r["status"] == "Approved" else None,
                     r["created_at"] if r["status"] == "Approved" else None, r["id"]))
        cur.execute("UPDATE qc_results SET migrated=TRUE WHERE id=%s", (r["id"],))
    return len(rows)

def init_database():
    # schema/*.sql: one idempotent file per section, executed in numeric order (000_core.sql first)
    schema_dir = os.path.join(BASE_DIR, "schema")
    schema = ""
    for fn in sorted(x for x in os.listdir(schema_dir) if x.endswith(".sql")):
        with open(os.path.join(schema_dir, fn), encoding="utf-8") as f:
            schema += f.read() + "\n"
    with db() as conn:
        cur = conn.cursor()
        # Stop with a clear message if an old table with the same name but different columns exists
        expected = {"app_users": "pw_hash", "app_settings": "value", "batch_serials": "last_no", "batches": "end_at",
                    "temperature_readings": "temp", "qc_results": "meets", "material_transactions": "auto",
                    "audit_log": "detail"}
        for tbl, col in expected.items():
            cur.execute("SELECT to_regclass(%s) AS t", ("public." + tbl,))
            if cur.fetchone()["t"]:
                cur.execute("SELECT 1 FROM information_schema.columns WHERE table_schema='public' "
                            "AND table_name=%s AND column_name=%s", (tbl, col))
                if not cur.fetchone():
                    raise RuntimeError("Table '%s' already exists with an older/different structure. "
                                       "Check it has no data you need, then drop it and start again." % tbl)
        cur.execute(schema)
        cur.execute("SELECT count(*) AS n FROM app_users")
        if cur.fetchone()["n"] == 0:
            for uid, pw, role in (("admin", "admin123", "admin"), ("operator", "operator123", "operator"),
                                  ("supervisor", "super123", "supervisor"), ("qc", "qc123", "qc"),
                                  ("qcsupervisor", "qcsuper123", "qc_supervisor")):
                cur.execute("INSERT INTO app_users (id, role, pw_hash, must_change) VALUES (%s,%s,%s,TRUE)",
                            (uid, role, generate_password_hash(pw)))
            audit(cur, "SYSTEM", "Initial users created (password change forced at first login)", user="system", role="system")
        else:
            cur.execute("SELECT 1 FROM app_users WHERE role='qc_supervisor'")
            if not cur.fetchone():
                cur.execute("SELECT 1 FROM app_users WHERE id='qcsupervisor'")
                if not cur.fetchone():
                    cur.execute("INSERT INTO app_users (id, role, pw_hash, must_change) VALUES ('qcsupervisor','qc_supervisor',%s,TRUE)",
                                (generate_password_hash("qcsuper123"),))
                    audit(cur, "SYSTEM", "QC Supervisor account 'qcsupervisor' added (password change forced)", user="system", role="system")
        cur.execute("SELECT count(*) AS n FROM app_settings")
        if cur.fetchone()["n"] == 0:
            for k, val in DEFAULT_CFG.items():
                cur.execute("INSERT INTO app_settings (key,value,updated_by) VALUES (%s,%s,'system')", (k, str(val)))
            audit(cur, "SYSTEM", "Settings initialised with original BMR/CAM/22-01 values", user="system", role="system")
        else:
            # earlier stage stored the plain prefix 'IBA'; the agreed batch number is IBA/II/YY/MM/NNN
            cur.execute("UPDATE app_settings SET value='IBA/II', updated_by='system', updated_at=now() WHERE key='prefix' AND value='IBA'")
            if cur.rowcount:
                audit(cur, "SYSTEM", "Batch prefix updated IBA → IBA/II", user="system", role="system")
        bmr_startup(cur)
        clog_startup(cur)
        doc_renames(cur)
        added, _d = migrate_names(cur, "system")
        if added:
            audit(cur, "SYSTEM", "%d existing name(s) added to the master lists (QC components, equipment, materials)" % added, user="system", role="system")
        n = migrate_legacy_qc(cur)
        if n:
            audit(cur, "SYSTEM", "%d earlier QC result(s) moved into the new samples table" % n, user="system", role="system")

