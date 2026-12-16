-- SECTION: Core    FILE VERSION: 1.0
-- Owns: settings, batch serial numbers, audit trail (append-only), alerts
-- Safe to run on every start (idempotent): new databases get everything, existing ones are upgraded in place; nothing is dropped.
-- Executed by init_database() in numeric order of the files in this folder.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS app_settings (
  key         TEXT PRIMARY KEY,
  value       TEXT NOT NULL,
  updated_by  TEXT,
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS batch_serials (
  prefix  TEXT NOT NULL,
  yymm    TEXT NOT NULL,
  last_no INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (prefix, yymm)
);
CREATE TABLE IF NOT EXISTS alerts (
  id         BIGSERIAL PRIMARY KEY,
  kind       TEXT NOT NULL,
  severity   TEXT NOT NULL DEFAULT 'warning',
  batch_no   TEXT,
  reactor    TEXT,
  ref_id     BIGINT,
  message    TEXT NOT NULL,
  roles      TEXT,
  raised_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  raised_by  TEXT,
  status     TEXT NOT NULL DEFAULT 'Open',
  ack_by     TEXT,
  ack_at     TIMESTAMPTZ,
  closed_by  TEXT,
  closed_at  TIMESTAMPTZ,
  close_note TEXT
);
CREATE INDEX IF NOT EXISTS ix_alerts_open ON alerts (status, kind);
CREATE TABLE IF NOT EXISTS audit_log (
  id      BIGSERIAL PRIMARY KEY,
  at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  user_id TEXT,
  role    TEXT,
  action  TEXT NOT NULL,
  detail  TEXT
);
-- Audit trail is append-only: no edits, no deletes
CREATE OR REPLACE FUNCTION audit_block_change() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'audit_log is append-only'; END; $$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS audit_no_update ON audit_log;
CREATE TRIGGER audit_no_update BEFORE UPDATE OR DELETE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION audit_block_change();
DROP TRIGGER IF EXISTS audit_no_truncate ON audit_log;
CREATE TRIGGER audit_no_truncate BEFORE TRUNCATE ON audit_log
  FOR EACH STATEMENT EXECUTE FUNCTION audit_block_change();
CREATE INDEX IF NOT EXISTS ix_alerts_raised ON alerts (raised_at DESC);
