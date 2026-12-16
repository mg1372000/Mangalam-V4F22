-- SECTION: Overtime    FILE VERSION: 1.0
-- Owns: overtime requests
-- Safe to run on every start (idempotent): new databases get everything, existing ones are upgraded in place; nothing is dropped.
-- Executed by init_database() in numeric order of the files in this folder.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS ot_requests (
  id          SERIAL PRIMARY KEY,
  user_id     TEXT NOT NULL,
  emp_name    TEXT NOT NULL,
  emp_no      TEXT NOT NULL DEFAULT '',
  login_id    TEXT NOT NULL,
  plant       TEXT NOT NULL DEFAULT '',
  department  TEXT NOT NULL,
  designation TEXT NOT NULL DEFAULT '',
  ot_date     DATE NOT NULL,
  regular_shift TEXT NOT NULL,
  extra_shift TEXT NOT NULL DEFAULT '',
  hours       NUMERIC(6,2) NOT NULL CHECK (hours > 0),
  reason      TEXT NOT NULL,
  reason_other TEXT NOT NULL DEFAULT '',
  details     TEXT NOT NULL DEFAULT '',
  remarks     TEXT NOT NULL DEFAULT '',
  status      TEXT NOT NULL DEFAULT 'Pending Approval' CHECK (status IN ('Pending Approval','Approved','Rejected')),
  decided_by  TEXT,
  decided_at  TIMESTAMPTZ,
  approval_remarks TEXT NOT NULL DEFAULT '',
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_ot_user ON ot_requests (user_id, ot_date);
CREATE INDEX IF NOT EXISTS ix_ot_dept ON ot_requests (department, status, ot_date);
