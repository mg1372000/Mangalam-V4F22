-- SECTION: Master lists    FILE VERSION: 1.0
-- Owns: the shared lists (QC components, equipment, materials) used by every BMR, Column and Flaker.
-- Safe to run on every start (idempotent). Nothing is dropped.
SET TIME ZONE 'Asia/Kolkata';
CREATE TABLE IF NOT EXISTS master_items (
  kind       TEXT NOT NULL,                       -- 'qc' | 'equip' | 'material'
  name       TEXT NOT NULL,
  unit       TEXT NOT NULL DEFAULT '',
  lo         NUMERIC,                             -- QC component: default minimum %
  hi         NUMERIC,                             -- QC component: default maximum %
  tag        TEXT NOT NULL DEFAULT '',            -- equipment tag number
  area       TEXT NOT NULL DEFAULT '',            -- equipment area / type
  active     BOOLEAN NOT NULL DEFAULT TRUE,
  locked     BOOLEAN NOT NULL DEFAULT FALSE,      -- name is used by a formula or fixed BMR line: rename not allowed
  created_by TEXT NOT NULL DEFAULT 'system',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (kind, name)
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_master_items_lower ON master_items (kind, lower(name));
