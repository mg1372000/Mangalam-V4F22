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
