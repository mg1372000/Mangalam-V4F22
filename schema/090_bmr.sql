-- SECTION: BMR master    FILE VERSION: 1.0
-- Owns: versioned BMR masters (one row per saved version), custom processes created by copy, per-batch BMR record.
-- Safe to run on every start (idempotent).
CREATE TABLE IF NOT EXISTS bmr_masters (
  id         SERIAL PRIMARY KEY,
  process    TEXT NOT NULL,
  version    INT  NOT NULL,
  data       JSONB NOT NULL,
  reason     TEXT NOT NULL DEFAULT '',
  created_by TEXT NOT NULL DEFAULT 'system',
  signed_by  TEXT NOT NULL DEFAULT 'system',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (process, version)
);
CREATE TABLE IF NOT EXISTS bmr_processes (
  name       TEXT PRIMARY KEY,
  code       TEXT NOT NULL UNIQUE,
  copy_of    TEXT NOT NULL,
  created_by TEXT NOT NULL DEFAULT 'system',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS batch_bmr (
  batch_no   TEXT PRIMARY KEY,
  master_id  INT NOT NULL REFERENCES bmr_masters(id),
  data       JSONB NOT NULL DEFAULT '{}'::jsonb,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE batch_bmr ADD COLUMN IF NOT EXISTS master_snapshot JSONB;

-- Request IDs of "add" entries (readings, log rows, deviations). A repeated send of the same ID (for example after a lost reply) is recognised and not stored twice. Additive; nothing is changed or dropped.
CREATE TABLE IF NOT EXISTS request_ids (
  req_id     TEXT PRIMARY KEY,
  batch_no   TEXT NOT NULL,
  user_id    TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- Scope retries to the original operation and expire IDs only after the
-- 7-day client draft window plus a 23-day grace period. Existing IDs remain
-- present and are marked legacy so they cannot suppress a different action.
ALTER TABLE request_ids ADD COLUMN IF NOT EXISTS operation TEXT NOT NULL DEFAULT 'legacy';
CREATE INDEX IF NOT EXISTS request_ids_created_at_idx ON request_ids (created_at);
