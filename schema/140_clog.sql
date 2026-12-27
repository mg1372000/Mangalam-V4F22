-- SECTION: Column log sheet    FILE VERSION: 1.0
-- Owns: hourly e-log sheets of the distillation columns (settings, change log, one sheet per column and date). Idempotent.
CREATE TABLE IF NOT EXISTS clog_columns (
  id        TEXT PRIMARY KEY,
  name      TEXT NOT NULL,
  reviewer  TEXT NOT NULL DEFAULT 'Checked By',
  active    BOOLEAN NOT NULL DEFAULT TRUE,
  params    JSONB NOT NULL DEFAULT '[]'::jsonb,
  shifts    JSONB NOT NULL DEFAULT '["07:00","15:00","23:00"]'::jsonb,
  totals    JSONB NOT NULL DEFAULT '{"feed":true,"top":true,"bottom":true}'::jsonb,
  comps     JSONB NOT NULL DEFAULT '[]'::jsonb,
  signoff   JSONB NOT NULL DEFAULT '{"chk":true,"qa":true}'::jsonb,
  sort      INTEGER NOT NULL DEFAULT 0,
  version   INTEGER NOT NULL DEFAULT 1,
  updated_by TEXT,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS clog_changes (
  id        BIGSERIAL PRIMARY KEY,
  column_id TEXT NOT NULL,
  version   INTEGER NOT NULL,
  summary   TEXT NOT NULL DEFAULT '',
  reason    TEXT NOT NULL DEFAULT '',
  by_user   TEXT NOT NULL,
  at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS clog_sheets (
  column_id TEXT NOT NULL,
  log_date  DATE NOT NULL,
  data      JSONB NOT NULL DEFAULT '{}'::jsonb,
  version   INTEGER NOT NULL DEFAULT 0,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (column_id, log_date)
);

-- F20: highlighted sums with specification (e.g. Alpha + Beta + T+C, NLT 90 %)
ALTER TABLE clog_columns ADD COLUMN IF NOT EXISTS sums JSONB NOT NULL DEFAULT '[]'::jsonb;

-- Optional explicit link to the existing Column Master equipment record.
-- Nullable rollout preserves all existing logsheet IDs and historical sheet rows.
ALTER TABLE clog_columns ADD COLUMN IF NOT EXISTS equipment_name TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS ux_clog_equipment_name ON clog_columns (equipment_name) WHERE equipment_name IS NOT NULL;
