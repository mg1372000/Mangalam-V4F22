-- SECTION: HR leave FILE VERSION: 1.0
-- Company-specific leave types, yearly allocations and configurable sequential approval workflows.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS hr_leave_types (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  code TEXT NOT NULL,
  name TEXT NOT NULL,
  paid BOOLEAN NOT NULL DEFAULT TRUE,
  half_day_allowed BOOLEAN NOT NULL DEFAULT TRUE,
  carry_forward_allowed BOOLEAN NOT NULL DEFAULT FALSE,
  carry_forward_limit NUMERIC(7,2) NOT NULL DEFAULT 0 CHECK (carry_forward_limit>=0),
  encashment_allowed BOOLEAN NOT NULL DEFAULT FALSE,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(company_id,code),
  CHECK (length(trim(name)) BETWEEN 1 AND 100)
);

CREATE TABLE IF NOT EXISTS hr_leave_workflows (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  name TEXT NOT NULL,
  is_default BOOLEAN NOT NULL DEFAULT FALSE,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(company_id,name)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_hr_leave_default_workflow ON hr_leave_workflows(company_id) WHERE is_default AND active;

CREATE TABLE IF NOT EXISTS hr_leave_workflow_steps (
  id BIGSERIAL PRIMARY KEY,
  workflow_id BIGINT NOT NULL REFERENCES hr_leave_workflows(id) ON DELETE CASCADE,
  step_no INTEGER NOT NULL CHECK (step_no>0),
  approver_type TEXT NOT NULL CHECK (approver_type IN ('Manager','Role','User')),
  approver_role TEXT,
  approver_user_id TEXT REFERENCES app_users(id) ON DELETE RESTRICT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(workflow_id,step_no),
  CHECK ((approver_type='Manager' AND approver_role IS NULL AND approver_user_id IS NULL)
      OR (approver_type='Role' AND approver_role IS NOT NULL AND approver_user_id IS NULL)
      OR (approver_type='User' AND approver_user_id IS NOT NULL AND approver_role IS NULL))
);

CREATE TABLE IF NOT EXISTS hr_leave_balances (
  id BIGSERIAL PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  leave_type_id BIGINT NOT NULL REFERENCES hr_leave_types(id) ON DELETE RESTRICT,
  leave_year INTEGER NOT NULL,
  allocated NUMERIC(7,2) NOT NULL DEFAULT 0 CHECK (allocated>=0),
  carried_forward NUMERIC(7,2) NOT NULL DEFAULT 0 CHECK (carried_forward>=0),
  adjustment NUMERIC(7,2) NOT NULL DEFAULT 0,
  used NUMERIC(7,2) NOT NULL DEFAULT 0 CHECK (used>=0),
  encashed NUMERIC(7,2) NOT NULL DEFAULT 0 CHECK (encashed>=0),
  updated_by TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(user_id,leave_type_id,leave_year)
);

CREATE TABLE IF NOT EXISTS hr_leave_requests (
  id BIGSERIAL PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  leave_type_id BIGINT NOT NULL REFERENCES hr_leave_types(id) ON DELETE RESTRICT,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  days NUMERIC(7,2) NOT NULL CHECK (days>0),
  half_day BOOLEAN NOT NULL DEFAULT FALSE,
  reason TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending','Approved','Rejected','Cancelled')),
  current_step INTEGER NOT NULL DEFAULT 1,
  submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  decided_at TIMESTAMPTZ,
  CHECK (end_date>=start_date)
);
CREATE INDEX IF NOT EXISTS ix_hr_leave_requests_user ON hr_leave_requests(user_id,start_date DESC);
CREATE INDEX IF NOT EXISTS ix_hr_leave_requests_queue ON hr_leave_requests(company_id,status,current_step);

CREATE TABLE IF NOT EXISTS hr_leave_request_approvals (
  id BIGSERIAL PRIMARY KEY,
  request_id BIGINT NOT NULL REFERENCES hr_leave_requests(id) ON DELETE RESTRICT,
  step_no INTEGER NOT NULL,
  approver_type TEXT NOT NULL,
  approver_role TEXT,
  approver_user_id TEXT REFERENCES app_users(id) ON DELETE RESTRICT,
  status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending','Approved','Rejected','Skipped')),
  remarks TEXT NOT NULL DEFAULT '',
  decided_at TIMESTAMPTZ,
  UNIQUE(request_id,step_no)
);
CREATE INDEX IF NOT EXISTS ix_hr_leave_approval_queue ON hr_leave_request_approvals(status,approver_role,approver_user_id,request_id);

ALTER TABLE hr_leave_balance_events DROP CONSTRAINT IF EXISTS hr_leave_balance_events_event_type_check;
ALTER TABLE hr_leave_balance_events ADD CONSTRAINT hr_leave_balance_events_event_type_check
  CHECK (event_type IN ('Allocation','Carry Forward','Adjustment','Encashment','Leave Used','Comp Off'));

CREATE TABLE IF NOT EXISTS hr_leave_balance_events (
  id BIGSERIAL PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  leave_type_id BIGINT NOT NULL REFERENCES hr_leave_types(id) ON DELETE RESTRICT,
  leave_year INTEGER NOT NULL,
  event_type TEXT NOT NULL CHECK (event_type IN ('Allocation','Carry Forward','Adjustment','Encashment','Leave Used','Comp Off')),
  amount NUMERIC(7,2) NOT NULL,
  remarks TEXT NOT NULL DEFAULT '',
  recorded_by TEXT NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION hr_leave_events_immutable() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'HR leave balance events are append-only'; END; $$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS hr_leave_events_no_change ON hr_leave_balance_events;
CREATE TRIGGER hr_leave_events_no_change BEFORE UPDATE OR DELETE ON hr_leave_balance_events
  FOR EACH ROW EXECUTE FUNCTION hr_leave_events_immutable();
DROP TRIGGER IF EXISTS hr_leave_events_no_truncate ON hr_leave_balance_events;
CREATE TRIGGER hr_leave_events_no_truncate BEFORE TRUNCATE ON hr_leave_balance_events
  FOR EACH STATEMENT EXECUTE FUNCTION hr_leave_events_immutable();
