-- SECTION: Suggestions    FILE VERSION: 1.0
-- Owns: suggestions and approval history
-- Safe to run on every start (idempotent): new databases get everything, existing ones are upgraded in place; nothing is dropped.
-- Executed by init_database() in numeric order of the files in this folder.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS suggestions (
  id          SERIAL PRIMARY KEY,
  user_id     TEXT NOT NULL,
  emp_name    TEXT NOT NULL,
  emp_no      TEXT NOT NULL DEFAULT '',
  login_id    TEXT NOT NULL,
  route_dept  TEXT NOT NULL DEFAULT '',     -- the employee's own department (decides the approving Manager)
  plant       TEXT NOT NULL DEFAULT '',
  department  TEXT NOT NULL DEFAULT '',
  category    TEXT NOT NULL,
  location    TEXT NOT NULL DEFAULT '',
  title       TEXT NOT NULL,
  details     TEXT NOT NULL,
  benefit     TEXT NOT NULL DEFAULT '',
  status      TEXT NOT NULL DEFAULT 'Pending Approval' CHECK (status IN ('Pending Approval','Approved','Rejected')),
  decided_by  TEXT,
  decided_at  TIMESTAMPTZ,
  manager_remarks TEXT NOT NULL DEFAULT '',
  att_name    TEXT,
  att_size    INTEGER,
  att_data    BYTEA,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_sug_user ON suggestions (user_id);
CREATE INDEX IF NOT EXISTS ix_sug_status ON suggestions (status, created_at);
CREATE TABLE IF NOT EXISTS approval_history (
  id      SERIAL PRIMARY KEY,
  kind    TEXT NOT NULL,            -- 'suggestion' | 'overtime'
  ref_id  INTEGER NOT NULL,
  action  TEXT NOT NULL,            -- Submitted / Approved / Rejected
  by_user TEXT NOT NULL,
  role    TEXT NOT NULL DEFAULT '',
  remarks TEXT NOT NULL DEFAULT '',
  at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_apphist ON approval_history (kind, ref_id);
