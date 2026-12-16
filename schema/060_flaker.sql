-- SECTION: Flaker    FILE VERSION: 1.0
-- Owns: flaker grades and entries
-- Safe to run on every start (idempotent): new databases get everything, existing ones are upgraded in place; nothing is dropped.
-- Executed by init_database() in numeric order of the files in this folder.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS flaker_grades (
  name         TEXT PRIMARY KEY,
  suffix       TEXT NOT NULL,
  kg_bag       NUMERIC NOT NULL CHECK (kg_bag > 0),
  sample_hours NUMERIC,                                 -- sample reminder frequency (empty = no reminder)
  comps        JSONB NOT NULL DEFAULT '[]'::jsonb,      -- empty = use the default list
  active       BOOLEAN NOT NULL DEFAULT TRUE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS flaker_entries (
  id        BIGSERIAL PRIMARY KEY,
  batch_no  TEXT NOT NULL,                              -- e.g. A/26/K/028
  grade     TEXT NOT NULL,
  at        TIMESTAMPTZ NOT NULL,
  bag_from  INTEGER NOT NULL,
  bag_to    INTEGER NOT NULL CHECK (bag_to >= bag_from),
  bags      INTEGER NOT NULL,
  kg        NUMERIC NOT NULL,
  note      TEXT NOT NULL DEFAULT '',
  by_user   TEXT,
  shift     TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_flkent ON flaker_entries (batch_no, at);
CREATE INDEX IF NOT EXISTS ix_flkent_at ON flaker_entries (at DESC);
ALTER TABLE flaker_entries ADD COLUMN IF NOT EXISTS operator TEXT NOT NULL DEFAULT '';
