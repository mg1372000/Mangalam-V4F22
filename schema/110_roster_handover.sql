-- SECTION: Shift roster + multi-person handover    FILE VERSION: 1.0
-- Owns: duty_roster (operators on duty per shift, permanent QC list), handovers.incomings
-- Safe to run on every start (idempotent).
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS duty_roster (
  kind      TEXT NOT NULL,            -- 'prod' (per shift) or 'qc' (permanent list)
  shift_key TEXT NOT NULL,            -- 'YYYY-MM-DD|A' for prod, 'all' for qc
  user_id   TEXT NOT NULL,
  set_by    TEXT,
  set_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (kind, shift_key, user_id)
);

ALTER TABLE handovers ADD COLUMN IF NOT EXISTS incomings JSONB;
ALTER TABLE handovers ADD COLUMN IF NOT EXISTS kind TEXT NOT NULL DEFAULT 'operator';   -- operator | supervisor
