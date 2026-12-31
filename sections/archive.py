"""Verified-batch archive, historical retrieval and on-demand PDF endpoints.

The active database remains the system of record. Archive writes are append-only
revisions in a separately configured PostgreSQL database; no source row is
deleted or redirected by this module.
"""
import hashlib
import html
from collections import defaultdict
from contextlib import contextmanager
import io
import json
import re
from datetime import date, datetime
from decimal import Decimal

from flask import Response, g, jsonify, request

from psycopg.types.json import Jsonb
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Preformatted,
    KeepTogether,
)

from archive_store import archive_db
from core import app, ApiError, BATCH_MAP, allowed_procs, db, num, out_iso, out_local, require

# Names from other sections; app.py links them after all sections are loaded.
NEEDS_FROM = {"batches": ["batch_out"], "qc": ["sample_out"], "bmr": ["master_out"]}

SECTION = "Completed BMR archive"
VERSION = "1.0"


def _normalise(value):
    """Convert PostgreSQL values into deterministic JSON-compatible values."""
    if isinstance(value, dict):
        return {str(k): _normalise(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalise(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, bytes):
        return {"encoding": "base64", "value": __import__("base64").b64encode(value).decode("ascii")}
    return value


def _canonical_json(value):
    return json.dumps(_normalise(value), ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), default=str)


def _payload_checksum(payload):
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def _archive_revision_for(existing_checksum, new_checksum, current_revision):
    """Pure decision helper, also used by unit tests."""
    if existing_checksum == new_checksum:
        return "unchanged", int(current_revision or 1)
    return "new_revision", int(current_revision or 0) + 1


def _archive_eligible(status):
    """Only Released is terminal; Verified BMRs remain editable in this build."""
    return status == "Released"


def _rows(cur, table, sql, params):
    cur.execute("SELECT to_regclass(%s) AS t", ("public." + table,))
    if not cur.fetchone()["t"]:
        return []
    cur.execute(sql, params)
    return [_normalise(dict(r)) for r in cur.fetchall()]


def _snapshot_batch(batch_no):
    """Take one consistent snapshot of the batch and all known dependent records."""
    with db() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        cur = conn.cursor()
        cur.execute("SELECT * FROM batches WHERE batch_no=%s", (batch_no,))
        batch = cur.fetchone()
        if not batch:
            raise ApiError("Batch not found in the active database.", 404)
        batch = _normalise(dict(batch))
        if not _archive_eligible(batch["status"]):
            raise ApiError("Only Released batches can be archived. Verified batches remain editable until final release.", 409)

        tables = {}
        tables["temperature_readings"] = _rows(
            cur, "temperature_readings",
            "SELECT * FROM temperature_readings WHERE batch_no=%s ORDER BY id", (batch_no,))
        tables["batch_consumption"] = _rows(
            cur, "batch_consumption",
            "SELECT * FROM batch_consumption WHERE batch_no=%s ORDER BY item", (batch_no,))
        tables["batch_sources"] = _rows(
            cur, "batch_sources",
            "SELECT * FROM batch_sources WHERE batch_no=%s OR src_batch=%s ORDER BY id",
            (batch_no, batch_no))
        linked_batches = sorted(
            ({x.get("src_batch") for x in tables["batch_sources"] if x.get("src_batch")}
             | {x.get("batch_no") for x in tables["batch_sources"] if x.get("batch_no")})
            - {batch_no}
        )
        if linked_batches:
            tables["related_batches"] = _rows(
                cur, "batches",
                "SELECT * FROM batches WHERE batch_no = ANY(%s) ORDER BY batch_no",
                (linked_batches,))
            tables["related_batch_samples"] = _rows(
                cur, "samples",
                "SELECT * FROM samples WHERE batch_no = ANY(%s) ORDER BY batch_no,id",
                (linked_batches,))
            related_sample_ids = [int(x["id"]) for x in tables["related_batch_samples"] if x.get("id") is not None]
            tables["related_sample_history"] = _rows(
                cur, "sample_history",
                "SELECT * FROM sample_history WHERE sample_id = ANY(%s) ORDER BY id",
                (related_sample_ids,)) if related_sample_ids else []
        else:
            tables["related_batches"] = []
            tables["related_batch_samples"] = []
            tables["related_sample_history"] = []
        tables["batch_bmr"] = _rows(
            cur, "batch_bmr",
            "SELECT * FROM batch_bmr WHERE batch_no=%s", (batch_no,))
        tables["samples"] = _rows(
            cur, "samples",
            "SELECT * FROM samples WHERE batch_no=%s ORDER BY id", (batch_no,))
        sample_ids = [int(x["id"]) for x in tables["samples"] if x.get("id") is not None]
        if sample_ids:
            tables["sample_history"] = _rows(
                cur, "sample_history",
                "SELECT * FROM sample_history WHERE sample_id = ANY(%s) ORDER BY id",
                (sample_ids,))
        else:
            tables["sample_history"] = []
        tables["qc_results"] = _rows(
            cur, "qc_results",
            "SELECT * FROM qc_results WHERE batch_no=%s ORDER BY id", (batch_no,))
        tables["material_transactions"] = _rows(
            cur, "material_transactions",
            "SELECT * FROM material_transactions WHERE batch_no=%s ORDER BY id", (batch_no,))
        tables["request_ids"] = _rows(
            cur, "request_ids",
            "SELECT * FROM request_ids WHERE batch_no=%s ORDER BY created_at, req_id", (batch_no,))
        tables["alerts"] = _rows(
            cur, "alerts",
            "SELECT * FROM alerts WHERE batch_no=%s ORDER BY id", (batch_no,))
        # Audit entries use free-text details in this application. This captures
        # matching batch references without pretending the audit table has a FK.
        tables["audit_log_matches"] = _rows(
            cur, "audit_log",
            "SELECT * FROM audit_log WHERE detail ILIKE %s ORDER BY at, id",
            ("%" + batch_no + "%",))

        master_ids = [int(x["master_id"]) for x in tables["batch_bmr"]
                      if x.get("master_id") is not None]
        if master_ids:
            tables["bmr_masters"] = _rows(
                cur, "bmr_masters",
                "SELECT * FROM bmr_masters WHERE id = ANY(%s) ORDER BY id",
                (master_ids,))
        else:
            tables["bmr_masters"] = []
        tables["bmr_processes"] = _rows(
            cur, "bmr_processes",
            "SELECT * FROM bmr_processes WHERE name=%s", (batch["process"],))

        payload = {
            "format": "mangalam-bmr-archive-v1",
            "batch": batch,
            "tables": tables,
            "snapshot": {
                "batch_no": batch_no,
                "status": batch["status"],
                "process": batch["process"],
                "source_updated_at": batch.get("updated_at"),
            },
        }
        return payload


def _write_archive(batch_no, payload, checksum, actor):
    with archive_db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (batch_no,))
        cur.execute("SELECT to_regclass('public.archive_batches') AS t")
        if not cur.fetchone()["t"]:
            raise RuntimeError("Archive schema is missing. Run archive_schema.sql against ARCHIVE_DATABASE_URL first.")
        cur.execute("SELECT checksum, current_revision FROM archive_batches WHERE batch_no=%s FOR UPDATE",
                    (batch_no,))
        existing = cur.fetchone()
        if existing:
            action, revision = _archive_revision_for(
                existing["checksum"], checksum, existing["current_revision"])
        else:
            action, revision = "new_revision", 1

        if action == "new_revision":
            cur.execute(
                "INSERT INTO archive_batch_revisions "
                "(batch_no,revision,checksum,payload,archived_by) VALUES (%s,%s,%s,%s,%s)",
                (batch_no, revision, checksum, Jsonb(payload), actor or "system"))
            cur.execute(
                "INSERT INTO archive_batches "
                "(batch_no,process,source_status,source_updated_at,checksum,current_revision,payload) "
                "VALUES (%s,%s,%s,%s::timestamptz,%s,%s,%s) "
                "ON CONFLICT (batch_no) DO UPDATE SET "
                "process=EXCLUDED.process, source_status=EXCLUDED.source_status, "
                "source_updated_at=EXCLUDED.source_updated_at, checksum=EXCLUDED.checksum, "
                "current_revision=EXCLUDED.current_revision, payload=EXCLUDED.payload, updated_at=now()",
                (batch_no, payload["batch"]["process"], payload["batch"]["status"],
                 payload["batch"].get("updated_at"), checksum, revision, Jsonb(payload)))
        cur.execute("SELECT payload FROM archive_batches WHERE batch_no=%s", (batch_no,))
        stored = _normalise(cur.fetchone()["payload"])
        if _payload_checksum(stored) != checksum:
            raise RuntimeError("Archive payload checksum verification failed after write.")
        cur.execute(
            "INSERT INTO archive_transfer_events (batch_no,event,details,actor) VALUES (%s,%s,%s,%s)",
            (batch_no, "ARCHIVED" if action == "new_revision" else "UNCHANGED",
             Jsonb({"revision": revision, "checksum": checksum}), actor or "system"))
    return action, revision


def _set_job(batch_no, status, error=""):
    with db() as conn:
        conn.execute(
            "INSERT INTO archive_transfer_jobs (batch_no,status,attempts,last_error,completed_at) "
            "VALUES (%s,%s,CASE WHEN %s='processing' THEN 1 ELSE 0 END,%s,"
            "CASE WHEN %s='done' THEN now() ELSE NULL END) "
            "ON CONFLICT (batch_no) DO UPDATE SET status=EXCLUDED.status, "
            "attempts=archive_transfer_jobs.attempts + CASE WHEN EXCLUDED.status='processing' THEN 1 ELSE 0 END, "
            "last_error=EXCLUDED.last_error, updated_at=now(), completed_at=EXCLUDED.completed_at",
            (batch_no, status, status, (error or "")[:2000], status))


def enqueue_archive(batch_no):
    with db() as conn:
        conn.execute(
            "INSERT INTO archive_transfer_jobs (batch_no,status) VALUES (%s,'pending') "
            "ON CONFLICT (batch_no) DO UPDATE SET "
            "status=CASE WHEN archive_transfer_jobs.status='done' THEN 'pending' "
            "ELSE archive_transfer_jobs.status END, last_error='', updated_at=now()",
            (batch_no,))


def transfer_batch(batch_no, actor="system"):
    """Copy a verified snapshot and keep every source row in the active DB."""
    _set_job(batch_no, "processing")
    try:
        payload = _snapshot_batch(batch_no)
        checksum = _payload_checksum(payload)
        action, revision = _write_archive(batch_no, payload, checksum, actor)
        _set_job(batch_no, "done")
        return {"batch": batch_no, "status": "done", "action": action,
                "revision": revision, "checksum": checksum}
    except Exception as exc:
        try:
            _set_job(batch_no, "failed", str(exc))
        except Exception:
            app.logger.exception("Could not update archive outbox for %s", batch_no)
        raise


def _archive_released_batch_if_needed(batch_no, actor):
    if not batch_no:
        return
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT status FROM batches WHERE batch_no=%s", (batch_no,))
        row = cur.fetchone()
    if row and row["status"] == "Released":
        enqueue_archive(batch_no)
        try:
            transfer_batch(batch_no, actor)
        except Exception:
            app.logger.exception("Released batch %s needs archive retry after a QC update", batch_no)


def _archive_access(payload, user):
    process = payload.get("batch", {}).get("process")
    if user.get("role") == "operator" and process not in allowed_procs(user):
        raise ApiError("You are not assigned to this process.", 403)


@contextmanager
def _archive_read_connection():
    try:
        conn = archive_db()
    except Exception as exc:
        raise ApiError("Archive database is unavailable. Check ARCHIVE_DATABASE_URL and network access.", 503) from exc
    try:
        with conn:
            yield conn
    except ApiError:
        raise
    except Exception as exc:
        raise ApiError("Archive database read failed. Check archive service health.", 503) from exc


def _read_archive(batch_no):
    with _archive_read_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT to_regclass('public.archive_batches') AS t")
        if not cur.fetchone()["t"]:
            raise ApiError("Archive database schema is not installed.", 503)
        cur.execute("SELECT * FROM archive_batches WHERE batch_no=%s", (batch_no,))
        row = cur.fetchone()
        if not row:
            raise ApiError("Archived batch not found.", 404)
        return _normalise(dict(row))


@app.route("/api/archive")
def archive_list():
    user = require()
    q = "%" + str(request.args.get("q") or "").strip()[:100] + "%"
    try:
        limit = max(1, min(100, int(request.args.get("limit", 20))))
        offset = max(0, int(request.args.get("offset", 0)))
    except (TypeError, ValueError):
        raise ApiError("Invalid archive pagination.")
    procs = allowed_procs(user)
    with archive_db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT batch_no,process,source_status,source_updated_at,current_revision,archived_at "
                    "FROM archive_batches WHERE process = ANY(%s) AND "
                    "(batch_no ILIKE %s OR process ILIKE %s) "
                    "ORDER BY source_updated_at DESC NULLS LAST,batch_no "
                    "OFFSET %s LIMIT %s", (procs, q, q, offset, limit + 1))
        rows = [_normalise(dict(r)) for r in cur.fetchall()]
    return jsonify({"rows": rows[:limit], "hasMore": len(rows) > limit})


@app.route("/api/archive/<path:no>")
def archive_get(no):
    user = require()
    row = _read_archive(no)
    _archive_access(row["payload"], user)
    return jsonify({"batch": row["payload"]["batch"], "tables": row["payload"]["tables"],
                    "revision": row["current_revision"], "checksum": row["checksum"],
                    "archivedAt": row["archived_at"]})


@app.route("/api/archive/<path:no>/revisions")
def archive_revisions(no):
    user = require()
    row = _read_archive(no)
    _archive_access(row["payload"], user)
    with archive_db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT revision,checksum,archived_by,archived_at FROM archive_batch_revisions "
                    "WHERE batch_no=%s ORDER BY revision DESC", (no,))
        revisions = [_normalise(dict(r)) for r in cur.fetchall()]
    return jsonify({"batch": no, "revisions": revisions})


@app.route("/api/archive/<path:no>/revisions/<int:revision>")
def archive_revision(no, revision):
    user = require()
    with archive_db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT payload,checksum,archived_at FROM archive_batch_revisions "
                    "WHERE batch_no=%s AND revision=%s", (no, revision))
        row = cur.fetchone()
    if not row:
        raise ApiError("Archive revision not found.", 404)
    payload = _normalise(dict(row))["payload"]
    _archive_access(payload, user)
    return jsonify({"batch": payload["batch"], "tables": payload["tables"],
                    "revision": revision, "checksum": row["checksum"],
                    "archivedAt": _normalise(row["archived_at"])})


@app.route("/api/archive/<path:no>/transfer", methods=["POST"])
def archive_transfer_one(no):
    user = require({"admin", "supervisor"})
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT process,status FROM batches WHERE batch_no=%s", (no,))
        row = cur.fetchone()
        if not row:
            raise ApiError("Batch not found.", 404)
        if user["role"] == "supervisor" and row["process"] not in allowed_procs(user):
            raise ApiError("You are not assigned to this process.", 403)
    enqueue_archive(no)
    try:
        return jsonify(transfer_batch(no, user["id"]))
    except ApiError:
        raise
    except Exception as exc:
        raise ApiError("Archive transfer failed and remains retryable. Check the archive job details.", 503) from exc


@app.route("/api/archive/jobs")
def archive_jobs():
    user = require({"admin", "supervisor"})
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT j.batch_no,b.process,j.status,j.attempts,j.last_error,j.queued_at,"
                    "j.updated_at,j.completed_at FROM archive_transfer_jobs j "
                    "JOIN batches b ON b.batch_no=j.batch_no "
                    "ORDER BY CASE j.status WHEN 'failed' THEN 0 WHEN 'pending' THEN 1 "
                    "WHEN 'processing' THEN 2 ELSE 3 END,j.queued_at DESC LIMIT 200")
        rows = cur.fetchall()
    if user["role"] == "supervisor":
        rows = [r for r in rows if r["process"] in allowed_procs(user)]
    return jsonify({"jobs": [_normalise(dict(r)) for r in rows]})


@app.route("/api/archive/retry", methods=["POST"])
def archive_retry():
    user = require({"admin", "supervisor"})
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT j.batch_no,b.process FROM archive_transfer_jobs j "
                    "JOIN batches b ON b.batch_no=j.batch_no "
                    "WHERE j.status IN ('pending','failed') OR "
                    "(j.status='processing' AND j.updated_at < now() - interval '10 minutes') "
                    "ORDER BY j.queued_at LIMIT 100")
        jobs = cur.fetchall()
    results = []
    for job in jobs:
        if user["role"] == "supervisor" and job["process"] not in allowed_procs(user):
            continue
        try:
            results.append(transfer_batch(job["batch_no"], user["id"]))
        except Exception as exc:
            results.append({"batch": job["batch_no"], "status": "failed", "error": str(exc)[:300]})
    return jsonify({"results": results, "processed": len(results)})


def _pdf_text(value, max_chars=12000):
    return html.escape(str(value if value is not None else ""))[:max_chars]


def _build_archive_pdf(row):
    payload = row["payload"]
    batch = payload.get("batch") or {}
    tables = payload.get("tables") or {}
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=14*mm, leftMargin=14*mm,
                            topMargin=14*mm, bottomMargin=14*mm,
                            title="Mangalam BMR " + str(batch.get("batch_no", "")))
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ArchiveTitle", parent=styles["Title"], alignment=TA_CENTER, fontSize=16))
    styles.add(ParagraphStyle(name="ArchiveSmall", parent=styles["BodyText"], fontSize=7, leading=9))
    styles.add(ParagraphStyle(name="ArchiveHeading", parent=styles["Heading2"], spaceBefore=9, spaceAfter=5))
    story = [
        Paragraph("MANGALAM — BATCH MANUFACTURING RECORD", styles["ArchiveTitle"]),
        Paragraph("Archived historical copy · Revision %s · SHA-256 %s" %
                  (row["current_revision"], _pdf_text(row["checksum"], 64)), styles["ArchiveSmall"]),
        Spacer(1, 8),
        Paragraph("Batch summary", styles["Heading2"]),
    ]
    fields = [
        ("Batch number", "batch_no"), ("Process", "process"), ("Status", "status"),
        ("Reactor", "reactor"), ("Batch size", "batch_size"), ("Operator", "operator"),
        ("Shift", "shift"), ("Start", "start_at"), ("End", "end_at"),
        ("Completed by", "completed_by"), ("Completed at", "completed_at"),
        ("Verified by", "approved_by"), ("Verified at", "approved_at"),
        ("Released by", "release_by"), ("Released at", "release_at"),
        ("Yield %", "yield_pct"), ("Remarks", "remarks"),
    ]
    data = [[Paragraph("<b>%s</b>" % _pdf_text(label), styles["ArchiveSmall"]),
             Paragraph(_pdf_text(batch.get(key)), styles["ArchiveSmall"])] for label, key in fields
            if batch.get(key) not in (None, "")]
    story.append(Table(data, colWidths=[42*mm, 130*mm], repeatRows=0,
                       style=TableStyle([("GRID",(0,0),(-1,-1),0.25,colors.grey),
                                         ("VALIGN",(0,0),(-1,-1),"TOP"),
                                         ("BACKGROUND",(0,0),(0,-1),colors.whitesmoke),
                                         ("LEFTPADDING",(0,0),(-1,-1),5),
                                         ("RIGHTPADDING",(0,0),(-1,-1),5)])))
    bmr_rows = tables.get("batch_bmr") or []
    master_rows = tables.get("bmr_masters") or []
    if bmr_rows or master_rows:
        story.append(Paragraph("BMR master and executed record", styles["ArchiveHeading"]))
        for heading, records in (("Executed BMR data", bmr_rows), ("Master version used", master_rows)):
            if records:
                story.append(Paragraph(heading, styles["Heading3"]))
                story.append(Preformatted(_canonical_json(records), styles["Code"], maxLineLength=105))
    samples = tables.get("samples") or []
    if samples:
        story.append(Paragraph("QC samples and results", styles["ArchiveHeading"]))
        sample_data = [[Paragraph("<b>%s</b>" % x, styles["ArchiveSmall"])
                        for x in ("Sample ID","Sample no.","A.R. no.","Purpose","Status","Analyst","Decision")]]
        for s in samples:
            sample_data.append([Paragraph(_pdf_text(s.get(k)), styles["ArchiveSmall"])
                                for k in ("id","sample_no","ar_no","purpose","status","entered_by","decided_by")])
        story.append(Table(sample_data, repeatRows=1, colWidths=[15*mm,24*mm,32*mm,22*mm,28*mm,25*mm,25*mm],
                           style=TableStyle([("GRID",(0,0),(-1,-1),0.25,colors.grey),
                                             ("BACKGROUND",(0,0),(-1,0),colors.whitesmoke),
                                             ("VALIGN",(0,0),(-1,-1),"TOP")])))
        story.append(Paragraph("QC sample history", styles["Heading3"]))
        story.append(Preformatted(_canonical_json(tables.get("sample_history") or []), styles["Code"], maxLineLength=105))
    for key, heading in (("temperature_readings","Temperature / process readings"),
                         ("batch_consumption","Material consumption"),
                         ("batch_sources","Batch source traceability"),
                         ("material_transactions","Material transactions"),
                         ("qc_results","Legacy QC results"),
                         ("audit_log_matches","Related audit-log matches"),
                         ("related_batches","Source / linked batch snapshots"),
                         ("related_batch_samples","Source batch QC samples"),
                         ("related_sample_history","Source batch QC history")):
        records = tables.get(key) or []
        if records:
            story.append(Paragraph(heading, styles["ArchiveHeading"]))
            story.append(Preformatted(_canonical_json(records), styles["Code"], maxLineLength=105))
    story.append(Spacer(1, 10))
    story.append(Paragraph("This PDF was generated on demand from the archived snapshot. "
                           "The archive record remains unchanged by PDF generation.", styles["ArchiveSmall"]))
    doc.build(story)
    return buf.getvalue()


def _revive(row, times=(), numbers=()):
    """An archived row (dates and decimals stored as text) back in the shape of a database row."""
    out = defaultdict(lambda: None, row)
    for k in times:
        if isinstance(out[k], str):
            out[k] = datetime.fromisoformat(out[k])
    for k in numbers:
        if isinstance(out[k], str):
            out[k] = float(out[k])
    return out


def _print_data(payload):
    """The snapshot in the same shape the live screens use, so it prints with the normal BMR layout."""
    batch = payload.get("batch") or {}
    tables = payload.get("tables") or {}
    no = batch.get("batch_no")
    b = _revive(batch,
                [c for _, c, k in BATCH_MAP if k == "ts"] +
                ["end_at", "completed_at", "vacant_from", "approved_at", "release_at", "created_at"],
                [c for _, c, k in BATCH_MAP if k in ("num", "numnull")] +
                ["quantity", "yield_pct", "yield_e", "yield_g"])
    readings = []
    for r in sorted(tables.get("temperature_readings") or [], key=lambda x: (x.get("at") or "", x.get("id") or 0)):
        r = _revive(r, ["at"], ["temp", "param2"])
        readings.append({"id": r["id"], "at": out_local(r["at"]), "temp": num(r["temp"]), "p2": num(r["param2"]),
                         "note": r["note"] or "", "by": r["by_user"]})
    consumption = []
    for r in tables.get("batch_consumption") or []:
        r = _revive(r, ["confirmed_at"], ["plan_min", "plan_max", "actual"])
        consumption.append({"item": r["item"], "min": r["plan_min"], "max": r["plan_max"], "actual": r["actual"],
                            "flagged": r["flagged"], "by": r["confirmed_by"], "at": out_iso(r["confirmed_at"])})
    out = batch_out(b, readings, consumption)
    out["sources"] = [{"src": x.get("src_batch"), "kg": float(x["kg"]) if x.get("kg") is not None else None}
                      for x in tables.get("batch_sources") or [] if x.get("batch_no") == no]
    samples = [sample_out(_revive(s, ["sent_at", "received_at", "entered_at", "decided_at"], ["total", "ratio"]))
               for s in tables.get("samples") or [] if not s.get("area")]
    bmr = None
    record = next(iter(tables.get("batch_bmr") or []), None)
    if record:
        master = next((m for m in tables.get("bmr_masters") or [] if m.get("id") == record.get("master_id")), None)
        if master:
            master = _revive(master, ["created_at"])
            if record.get("master_snapshot") is not None:
                master["data"] = record["master_snapshot"]   # the master frozen for this batch
            bmr = {"batch": no, "process": batch.get("process"), "workflow": batch.get("workflow"),
                   "master": master_out(master), "extra": record.get("data") or {}}
    return {"batch": out, "samples": samples, "bmr": bmr}


@app.route("/api/archive/<path:no>/print")
def archive_print(no):
    user = require()
    row = _read_archive(no)
    _archive_access(row["payload"], user)
    return jsonify(dict(_print_data(row["payload"]), revision=row["current_revision"], checksum=row["checksum"]))


@app.route("/api/archive/<path:no>/pdf")
def archive_pdf(no):
    user = require()
    row = _read_archive(no)
    _archive_access(row["payload"], user)
    pdf = _build_archive_pdf(row)
    filename = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(no))[:100] or "batch"
    return Response(pdf, mimetype="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="BMR_%s.pdf"' % filename,
                             "Cache-Control": "no-store"})


@app.after_request
def _archive_after_release(response):
    """Archive after final release, and append a new revision after later QC changes."""
    try:
        if response.status_code >= 400:
            return response
        actor = (g.get("user") or {}).get("id") or "system"
        endpoint = request.endpoint
        if endpoint == "release":
            _archive_released_batch_if_needed((request.view_args or {}).get("no"), actor)
        elif endpoint in {"send_sample", "receive_sample", "sample_result",
                          "sample_decision", "sample_edit", "approve_all"}:
            nos = set()
            if endpoint == "send_sample":
                no = (request.view_args or {}).get("no")
                if no:
                    nos.add(no)
            elif endpoint == "approve_all":
                # Approve-all can touch several released batches in one request.
                with db() as conn:
                    cur = conn.cursor()
                    cur.execute("SELECT DISTINCT s.batch_no FROM samples s "
                                "JOIN batches b ON b.batch_no=s.batch_no "
                                "WHERE b.status='Released' AND s.decided_at >= now() - interval '2 minutes'")
                    nos.update(r["batch_no"] for r in cur.fetchall())
            else:
                sid = (request.view_args or {}).get("sid")
                if sid is not None:
                    with db() as conn:
                        cur = conn.cursor()
                        cur.execute("SELECT batch_no FROM samples WHERE id=%s", (sid,))
                        row = cur.fetchone()
                    if row:
                        nos.add(row["batch_no"])
            for no in nos:
                try:
                    _archive_released_batch_if_needed(no, actor)
                except Exception:
                    app.logger.exception("QC change for released batch %s needs archive retry", no)
    except Exception:
        app.logger.exception("Archive post-release/QC hook failed")
    return response
