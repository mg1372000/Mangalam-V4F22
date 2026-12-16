-- SECTION: Column    FILE VERSION: 1.0
-- Owns: column equipment, parameters, batches, readings
-- Safe to run on every start (idempotent): new databases get everything, existing ones are upgraded in place; nothing is dropped.
-- Executed by init_database() in numeric order of the files in this folder.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS col_equipment (
  name        TEXT PRIMARY KEY,
  active      BOOLEAN NOT NULL DEFAULT TRUE,
  comps       JSONB NOT NULL DEFAULT '[]'::jsonb,      -- [{"n":"Camphene","min":null,"max":null}, ...]
  temp_min    NUMERIC, temp_max NUMERIC,
  p_min       NUMERIC, p_max    NUMERIC,
  interval_min INTEGER,                                 -- reading interval in minutes (empty = off)
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS col_readings (
  id        BIGSERIAL PRIMARY KEY,
  equip     TEXT NOT NULL,
  batch_no  TEXT NOT NULL,                              -- yymmdd
  at        TIMESTAMPTZ NOT NULL,
  temp      NUMERIC NOT NULL,
  pressure  NUMERIC NOT NULL,
  note      TEXT NOT NULL DEFAULT '',
  by_user   TEXT,
  shift     TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_colread ON col_readings (equip, at DESC);
-- ===== Phase 3: Column redesign, Flaker shared suffix, handover remarks =====
ALTER TABLE col_equipment ADD COLUMN IF NOT EXISTS product      TEXT NOT NULL DEFAULT '';
ALTER TABLE col_equipment ADD COLUMN IF NOT EXISTS prefix       TEXT NOT NULL DEFAULT '';
ALTER TABLE col_equipment ADD COLUMN IF NOT EXISTS format_no    TEXT NOT NULL DEFAULT 'PRII037-F03-01';
ALTER TABLE col_equipment ADD COLUMN IF NOT EXISTS signs        JSONB NOT NULL DEFAULT '[]'::jsonb;   -- [{"t":"Prepared by","n":"","d":""}, ...]
CREATE TABLE IF NOT EXISTS col_params (
  id        SERIAL PRIMARY KEY,
  equip     TEXT NOT NULL,
  name      TEXT NOT NULL,
  tag       TEXT NOT NULL DEFAULT '',
  unit      TEXT NOT NULL DEFAULT '',
  vmin      NUMERIC, vmax NUMERIC,
  sort_no   INTEGER NOT NULL DEFAULT 0,
  active    BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE (equip, name)
);
CREATE TABLE IF NOT EXISTS col_batches (
  id         SERIAL PRIMARY KEY,
  batch_no   TEXT NOT NULL,
  equip      TEXT NOT NULL,
  product    TEXT NOT NULL DEFAULT '',
  start_at   TIMESTAMPTZ NOT NULL,
  end_at     TIMESTAMPTZ,
  status     TEXT NOT NULL DEFAULT 'Running',          -- Running / Completed
  total_feed NUMERIC, total_top NUMERIC, total_bottom NUMERIC,
  checked_by TEXT NOT NULL DEFAULT '',
  operator   TEXT NOT NULL DEFAULT '',
  by_user    TEXT,
  end_by     TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (equip, batch_no)
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_colbatch_active ON col_batches (equip) WHERE status = 'Running';
ALTER TABLE col_readings ADD COLUMN IF NOT EXISTS vals JSONB NOT NULL DEFAULT '{}'::jsonb;   -- {"Feed": 1200, ...}
ALTER TABLE col_readings ALTER COLUMN temp DROP NOT NULL;
ALTER TABLE col_readings ALTER COLUMN pressure DROP NOT NULL;
ALTER TABLE col_readings ADD COLUMN IF NOT EXISTS operator TEXT NOT NULL DEFAULT '';
-- legacy Column batches (v3s6: one yymmdd number per column per day) become col_batches rows so old data keeps its number
INSERT INTO col_batches (batch_no, equip, product, start_at, end_at, status, operator, by_user)
SELECT r.batch_no, r.equip, '', min(r.at), max(r.at), 'Completed', '', min(r.by_user)
  FROM col_readings r WHERE r.batch_no <> '' GROUP BY r.batch_no, r.equip
ON CONFLICT (equip, batch_no) DO NOTHING;
-- default signature block and analysis table for existing columns; standard parameters for a column that has none yet
UPDATE col_equipment SET signs = '[{"t":"Prepared by","n":"","d":""},{"t":"Checked by","n":"","d":""},{"t":"Authorised by","n":"","d":""},{"t":"Approved by","n":"","d":""}]'::jsonb
 WHERE signs = '[]'::jsonb;
UPDATE col_equipment SET comps = '[{"n":"Acetic Acid","min":null,"max":null},{"n":"Xylene","min":null,"max":null},{"n":"Tricyclene","min":null,"max":null},{"n":"Camphene","min":null,"max":null},{"n":"Low boilers","min":null,"max":null},{"n":"IFA","min":null,"max":null},{"n":"IBA","min":null,"max":null},{"n":"HB","min":null,"max":null}]'::jsonb
 WHERE comps = '[]'::jsonb;
UPDATE col_equipment SET interval_min = 60 WHERE interval_min IS NULL;
INSERT INTO col_params (equip, name, tag, unit, sort_no)
SELECT e.name, p.n, p.t, p.u, p.o FROM col_equipment e,
 (VALUES ('Feed','FI5204','Kg/Hr',1),('Distillate','FI5303','Kg/Hr',2),('Reflux','FI5302','Kg/Hr',3),('Residue','FI5304','Kg/Hr',4),
         ('Column Top Temp','TI5301','°C',5),('Column Bottom Temp','TI5304','°C',6),('Column Top Vacuum','PIC5301','mmHg',7),
         ('Column Bottom Vacuum','PI5304','mmHg',8),('Distillate Tank Level','LIT-534/LIT-535','%',9),('Residue Tank Level','LI503T1','%',10)) AS p(n,t,u,o)
 WHERE NOT EXISTS (SELECT 1 FROM col_params x WHERE x.equip = e.name)
ON CONFLICT DO NOTHING;
