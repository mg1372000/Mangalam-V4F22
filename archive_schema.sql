-- Mangalam completed-BMR archive database schema.
-- Run this file ONLY against the separately configured ARCHIVE_DATABASE_URL database.
-- It is intentionally not run by the application's active-database startup migration.
BEGIN;
CREATE TABLE IF NOT EXISTS archive_batches (
  batch_no          TEXT PRIMARY KEY,
  process           TEXT NOT NULL,
  source_status     TEXT NOT NULL CHECK (source_status IN ('Verified','Released')),
  source_updated_at TIMESTAMPTZ,
  checksum          CHAR(64) NOT NULL,
  current_revision  INTEGER NOT NULL CHECK (current_revision >= 1),
  payload           JSONB NOT NULL,
  archived_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS archive_batch_revisions (
  batch_no       TEXT NOT NULL,
  revision       INTEGER NOT NULL CHECK (revision >= 1),
  checksum       CHAR(64) NOT NULL,
  payload        JSONB NOT NULL,
  archived_by    TEXT NOT NULL DEFAULT 'system',
  archived_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (batch_no, revision),
  UNIQUE (batch_no, checksum)
);
CREATE TABLE IF NOT EXISTS archive_transfer_events (
  id          BIGSERIAL PRIMARY KEY,
  batch_no    TEXT NOT NULL,
  event       TEXT NOT NULL,
  details     JSONB NOT NULL DEFAULT '{}'::jsonb,
  actor       TEXT NOT NULL DEFAULT 'system',
  at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_archive_batches_process_updated
  ON archive_batches (process, source_updated_at DESC);
CREATE INDEX IF NOT EXISTS ix_archive_batches_status
  ON archive_batches (source_status, archived_at DESC);
CREATE INDEX IF NOT EXISTS ix_archive_events_batch
  ON archive_transfer_events (batch_no, at DESC);
COMMIT;
