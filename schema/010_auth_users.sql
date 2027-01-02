-- SECTION: Auth and Users    FILE VERSION: 1.0
-- Owns: user accounts, per-tab sessions, organisation lists, manager departments
-- Safe to run on every start (idempotent): new databases get everything, existing ones are upgraded in place; nothing is dropped.
-- Executed by init_database() in numeric order of the files in this folder.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS app_users (
  id            TEXT PRIMARY KEY,
  role          TEXT NOT NULL,
  pw_hash       TEXT NOT NULL,
  active        BOOLEAN NOT NULL DEFAULT TRUE,
  must_change   BOOLEAN NOT NULL DEFAULT TRUE,
  fails         INTEGER NOT NULL DEFAULT 0,
  lock_until    TIMESTAMPTZ,
  last_login    TIMESTAMPTZ,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- Roles: admin, operator (Production Operator), supervisor (Production Supervisor), qc (QC Operator), qc_supervisor (QC Supervisor)
ALTER TABLE app_users DROP CONSTRAINT IF EXISTS app_users_role_check;
ALTER TABLE app_users ADD CONSTRAINT app_users_role_check
  CHECK (role IN ('admin','hr','employee','operator','supervisor','qc','qc_supervisor','manager','qa'));
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS processes TEXT NOT NULL DEFAULT '';
-- ===== Phase 2: profile, per-tab sessions, Manager role, Suggestions, Overtime =====
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS emp_name    TEXT NOT NULL DEFAULT '';
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS emp_no      TEXT NOT NULL DEFAULT '';
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS designation TEXT NOT NULL DEFAULT '';
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS plant       TEXT NOT NULL DEFAULT '';
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS department  TEXT NOT NULL DEFAULT '';
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS email       TEXT NOT NULL DEFAULT '';
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS prev_login  TIMESTAMPTZ;
CREATE TABLE IF NOT EXISTS app_sessions (
  token      TEXT PRIMARY KEY,
  uid        TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_seen  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_sessions_uid ON app_sessions (uid);
-- Admin-managed lists: kind = 'plant' | 'department' | 'designation'
CREATE TABLE IF NOT EXISTS org_lists (
  kind TEXT NOT NULL,
  name TEXT NOT NULL,
  PRIMARY KEY (kind, name)
);
CREATE TABLE IF NOT EXISTS manager_depts (
  user_id    TEXT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  department TEXT NOT NULL,
  PRIMARY KEY (user_id, department)
);
