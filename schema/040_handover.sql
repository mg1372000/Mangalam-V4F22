-- SECTION: Shift handover    FILE VERSION: 1.0
-- Owns: shift handovers
-- Safe to run on every start (idempotent): new databases get everything, existing ones are upgraded in place; nothing is dropped.
-- Executed by init_database() in numeric order of the files in this folder.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS handovers (
  id            BIGSERIAL PRIMARY KEY,
  process       TEXT NOT NULL DEFAULT 'Esterification',
  outgoing      TEXT NOT NULL,
  incoming      TEXT NOT NULL,
  shift_from    TEXT,
  shift_to      TEXT,
  submitted_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  remarks       TEXT,
  snapshot      JSONB,
  status        TEXT NOT NULL DEFAULT 'Pending',
  decided_by    TEXT,
  decided_at    TIMESTAMPTZ,
  reject_reason TEXT
);
CREATE INDEX IF NOT EXISTS ix_handovers_status ON handovers (status, id DESC);
