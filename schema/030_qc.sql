-- SECTION: QC    FILE VERSION: 1.0
-- Owns: samples, A.R. numbers, results history, legacy QC table
-- Safe to run on every start (idempotent): new databases get everything, existing ones are upgraded in place; nothing is dropped.
-- Executed by init_database() in numeric order of the files in this folder.
SET TIME ZONE 'Asia/Kolkata';

-- Earlier QC table (kept untouched; its rows are copied into 'samples' once)
CREATE TABLE IF NOT EXISTS qc_results (
  id           BIGSERIAL PRIMARY KEY,
  batch_no     TEXT NOT NULL REFERENCES batches(batch_no),
  ar_no        TEXT,
  sample_at    TIMESTAMPTZ,
  iba          NUMERIC NOT NULL,
  ratio        NUMERIC NOT NULL,
  analyst      TEXT,
  acid         NUMERIC, low_boilers NUMERIC, tricyclene NUMERIC, camphene NUMERIC,
  iso_fenchone NUMERIC, iba_component NUMERIC, high_boilers NUMERIC,
  status       TEXT NOT NULL,
  meets        BOOLEAN NOT NULL,
  remarks      TEXT,
  by_user      TEXT,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_qc_batch ON qc_results (batch_no, sample_at);
ALTER TABLE qc_results ADD COLUMN IF NOT EXISTS migrated BOOLEAN NOT NULL DEFAULT FALSE;
-- Samples: In-process / Final; sent by operator, received and tested by QC, approved by QC Supervisor
CREATE TABLE IF NOT EXISTS samples (
  id            BIGSERIAL PRIMARY KEY,
  batch_no      TEXT NOT NULL REFERENCES batches(batch_no),
  sample_type   TEXT NOT NULL DEFAULT 'Sample',
  ar_no         TEXT,
  sent_at       TIMESTAMPTZ,
  sent_by       TEXT,
  received_at   TIMESTAMPTZ,
  received_by   TEXT,
  components    JSONB NOT NULL DEFAULT '{}'::jsonb,
  total         NUMERIC,
  ratio         NUMERIC,
  total_reason  TEXT,
  meets         BOOLEAN,
  status        TEXT NOT NULL DEFAULT 'Sent',
  entered_by    TEXT,
  entered_at    TIMESTAMPTZ,
  remarks       TEXT,
  decided_by    TEXT,
  decided_at    TIMESTAMPTZ,
  decision_comment TEXT,
  reapprove_by  TEXT,
  version       INTEGER NOT NULL DEFAULT 1,
  legacy_qc_id  BIGINT,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_samples_batch ON samples (batch_no, id);
CREATE UNIQUE INDEX IF NOT EXISTS ux_samples_ar ON samples (ar_no) WHERE ar_no IS NOT NULL AND ar_no <> '';
-- Every result change keeps the old and new values
CREATE TABLE IF NOT EXISTS sample_history (
  id        BIGSERIAL PRIMARY KEY,
  sample_id BIGINT NOT NULL REFERENCES samples(id),
  at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  user_id   TEXT,
  action    TEXT NOT NULL,
  before    JSONB,
  after     JSONB,
  reason    TEXT
);
-- Update 2: sample type removed, yield from the last sample, planned consumption ranges set by Admin, A.R. suggestion, speed
ALTER TABLE samples DROP CONSTRAINT IF EXISTS samples_sample_type_check;
ALTER TABLE samples ALTER COLUMN sample_type SET DEFAULT 'Sample';
ALTER TABLE samples ADD COLUMN IF NOT EXISTS ar_at TIMESTAMPTZ;
UPDATE samples SET ar_at = COALESCE(received_at, created_at) WHERE ar_at IS NULL AND ar_no IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_samples_status ON samples (status);
CREATE INDEX IF NOT EXISTS ix_samples_arat ON samples (ar_at DESC);
-- Column / Flaker / sample remarks / overlap remark (this version)
ALTER TABLE samples DROP CONSTRAINT IF EXISTS samples_batch_no_fkey;          -- Column / Flaker samples carry their own batch number
ALTER TABLE samples ADD COLUMN IF NOT EXISTS area          TEXT NOT NULL DEFAULT '';   -- '' = reactor process, else Column / Flaker
ALTER TABLE samples ADD COLUMN IF NOT EXISTS equip         TEXT NOT NULL DEFAULT '';   -- column name or flaker grade
ALTER TABLE samples ADD COLUMN IF NOT EXISTS sent_remark   TEXT NOT NULL DEFAULT '';
ALTER TABLE samples ADD COLUMN IF NOT EXISTS result_remark TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS ix_samples_area ON samples (area, equip, id DESC);
ALTER TABLE samples ADD COLUMN IF NOT EXISTS operator TEXT NOT NULL DEFAULT '';
