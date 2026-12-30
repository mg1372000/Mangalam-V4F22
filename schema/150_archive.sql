-- SECTION: Archive transfer outbox
-- VERSION: 1.0
-- Safe, additive migration on the ACTIVE database. Does not move or delete batch data.
CREATE TABLE IF NOT EXISTS archive_transfer_jobs (
  batch_no       TEXT PRIMARY KEY REFERENCES batches(batch_no) ON DELETE RESTRICT,
  status         TEXT NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending','processing','done','failed')),
  attempts       INTEGER NOT NULL DEFAULT 0,
  last_error     TEXT NOT NULL DEFAULT '',
  queued_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at   TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_archive_transfer_jobs_status
  ON archive_transfer_jobs (status, queued_at);

ALTER TABLE archive_transfer_jobs DROP CONSTRAINT IF EXISTS archive_transfer_jobs_batch_no_fkey;
ALTER TABLE archive_transfer_jobs ADD CONSTRAINT archive_transfer_jobs_batch_no_fkey
  FOREIGN KEY (batch_no) REFERENCES batches(batch_no) ON UPDATE CASCADE ON DELETE RESTRICT;
