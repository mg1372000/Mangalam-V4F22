-- SECTION: Batches (BMR)    FILE VERSION: 1.0
-- Owns: batches, readings, reactor status, consumption, drafts, material transactions, source links
-- Safe to run on every start (idempotent): new databases get everything, existing ones are upgraded in place; nothing is dropped.
-- Executed by init_database() in numeric order of the files in this folder.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS batches (
  batch_no        TEXT PRIMARY KEY,
  reactor         TEXT NOT NULL,
  batch_size      NUMERIC NOT NULL,
  operator        TEXT,
  shift           TEXT,
  start_at        TIMESTAMPTZ,
  lot_ref         TEXT,
  fresh_aa        NUMERIC NOT NULL DEFAULT 0,
  fresh_purity    NUMERIC NOT NULL DEFAULT 0,
  rec_aa          NUMERIC NOT NULL DEFAULT 0,
  rec_purity      NUMERIC NOT NULL DEFAULT 0,
  rec_tc          NUMERIC NOT NULL DEFAULT 0,
  camphene        NUMERIC NOT NULL DEFAULT 0,
  cam_purity      NUMERIC NOT NULL DEFAULT 0,
  catalyst        TEXT,
  cat_qty         NUMERIC NOT NULL DEFAULT 0,
  topup           NUMERIC NOT NULL DEFAULT 0,
  reaction_start  TIMESTAMPTZ,
  reaction_end    TIMESTAMPTZ,
  settle_start    TIMESTAMPTZ,
  settle_end      TIMESTAMPTZ,
  end_at          TIMESTAMPTZ,
  tank            TEXT,
  initial_level   NUMERIC,
  final_level     NUMERIC,
  quantity        NUMERIC,
  remarks         TEXT,
  checklist_done  BOOLEAN NOT NULL DEFAULT FALSE,
  approval        TEXT NOT NULL DEFAULT 'Pending',
  approved_by     TEXT,
  approved_at     TIMESTAMPTZ,
  approval_note   TEXT,
  release_decision TEXT,
  release_reason  TEXT,
  release_by      TEXT,
  release_at      TIMESTAMPTZ,
  yield_pct       NUMERIC,
  created_by      TEXT,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- Stage 1 additions (kept safe for databases created by the earlier stage)
ALTER TABLE batches ADD COLUMN IF NOT EXISTS final_qty    NUMERIC;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS unreacted_tc_pct NUMERIC;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS iba_conv_pct NUMERIC;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS process     TEXT NOT NULL DEFAULT 'Esterification';
ALTER TABLE batches ADD COLUMN IF NOT EXISTS status       TEXT NOT NULL DEFAULT 'Running';
ALTER TABLE batches ADD COLUMN IF NOT EXISTS hold_reason  TEXT;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS cancel_reason TEXT;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS vacant_from  TIMESTAMPTZ;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS completed_at TIMESTAMPTZ;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS completed_by TEXT;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS yield_e      NUMERIC;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS yield_g      NUMERIC;
-- One-time status mapping for batches created before statuses existed
UPDATE batches SET status = CASE WHEN release_decision = 'Released' THEN 'Released' ELSE 'Verified' END,
                   vacant_from = COALESCE(vacant_from, end_at)
 WHERE end_at IS NOT NULL AND status = 'Running';
UPDATE batches SET status = 'Hold', hold_reason = release_reason
 WHERE end_at IS NULL AND release_decision = 'On Hold' AND status = 'Running';
-- A reactor can hold only one active batch: Running, Hold, or Completed (waiting for supervisor verification).
-- Vacant time starts when the supervisor verifies (status Verified) and ends when the next batch starts.
DROP INDEX IF EXISTS one_open_batch_per_reactor;
CREATE UNIQUE INDEX IF NOT EXISTS one_active_batch_per_reactor ON batches (reactor)
  WHERE status IN ('Running','Hold','Completed');
CREATE TABLE IF NOT EXISTS temperature_readings (
  id        BIGSERIAL PRIMARY KEY,
  batch_no  TEXT NOT NULL REFERENCES batches(batch_no),
  at        TIMESTAMPTZ NOT NULL,
  temp      NUMERIC NOT NULL,
  note      TEXT,
  by_user   TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_readings_batch ON temperature_readings (batch_no, at);
CREATE TABLE IF NOT EXISTS reactor_status (
  reactor TEXT PRIMARY KEY,
  status  TEXT NOT NULL,
  note    TEXT,
  by_user TEXT,
  at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS batch_consumption (
  batch_no     TEXT NOT NULL REFERENCES batches(batch_no),
  item         TEXT NOT NULL,
  planned      NUMERIC NOT NULL DEFAULT 0,
  actual       NUMERIC NOT NULL DEFAULT 0,
  flagged      BOOLEAN NOT NULL DEFAULT FALSE,
  confirmed_by TEXT,
  confirmed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (batch_no, item)
);
CREATE TABLE IF NOT EXISTS drafts (
  id         BIGSERIAL PRIMARY KEY,
  owner      TEXT NOT NULL,
  reactor    TEXT,
  payload    JSONB NOT NULL DEFAULT '{}'::jsonb,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS material_transactions (
  id        BIGSERIAL PRIMARY KEY,
  name      TEXT NOT NULL,
  type      TEXT NOT NULL,
  qty       NUMERIC NOT NULL,
  batch_no  TEXT,
  lot       TEXT,
  by_user   TEXT,
  auto      BOOLEAN NOT NULL DEFAULT FALSE,
  at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_mat_batch ON material_transactions (batch_no);
ALTER TABLE batches ADD COLUMN IF NOT EXISTS yield_approved BOOLEAN;
ALTER TABLE batch_consumption ADD COLUMN IF NOT EXISTS plan_min NUMERIC;
ALTER TABLE batch_consumption ADD COLUMN IF NOT EXISTS plan_max NUMERIC;
CREATE INDEX IF NOT EXISTS ix_batches_status ON batches (status);
CREATE INDEX IF NOT EXISTS ix_batches_proc_created ON batches (process, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_mat_at ON material_transactions (at DESC);
-- Stage 2: four processes, process-wise operator access, R-501 -> R-601 transfer links, second reading parameter, edit versions
ALTER TABLE batches ADD COLUMN IF NOT EXISTS inputs  JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE drafts  ADD COLUMN IF NOT EXISTS process TEXT NOT NULL DEFAULT 'Esterification';
ALTER TABLE temperature_readings ADD COLUMN IF NOT EXISTS param2 NUMERIC;
CREATE TABLE IF NOT EXISTS batch_sources (
  id        BIGSERIAL PRIMARY KEY,
  batch_no  TEXT NOT NULL REFERENCES batches(batch_no),   -- the R-601 (Dehydrogenation) batch
  src_batch TEXT NOT NULL REFERENCES batches(batch_no),   -- the R-501 (Saponification) batch it takes material from
  kg        NUMERIC NOT NULL CHECK (kg > 0),
  by_user   TEXT,
  at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (batch_no, src_batch)
);
CREATE INDEX IF NOT EXISTS ix_sources_src ON batch_sources (src_batch);
CREATE INDEX IF NOT EXISTS ix_batches_reactor ON batches (reactor, start_at);
ALTER TABLE batches ADD COLUMN IF NOT EXISTS overlap_remark TEXT NOT NULL DEFAULT '';
-- Workflow the batch was created under. NULL = batches that existed before the reactor-only start workflow (left exactly as they were); 'reactor-only-1' = set by Start Batch.
ALTER TABLE batches ADD COLUMN IF NOT EXISTS workflow TEXT;
