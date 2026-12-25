-- SECTION: HR foundation  FILE VERSION: 1.0
-- Idempotent HR foundation: companies, employee master, company-specific employee numbers and immutable employment history.
-- Existing app_users.role remains the application permission role; hr_employees.designation is a job title.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS hr_companies (
  id BIGSERIAL PRIMARY KEY,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (code ~ '^[A-Z0-9][A-Z0-9_-]{1,11}$'),
  CHECK (length(trim(name)) BETWEEN 2 AND 120)
);

CREATE TABLE IF NOT EXISTS hr_employee_id_sequences (
  company_id BIGINT PRIMARY KEY REFERENCES hr_companies(id) ON DELETE RESTRICT,
  last_no BIGINT NOT NULL DEFAULT 0 CHECK (last_no >= 0)
);

CREATE TABLE IF NOT EXISTS hr_employees (
  user_id TEXT PRIMARY KEY REFERENCES app_users(id) ON DELETE RESTRICT,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  employee_no TEXT NOT NULL,
  full_name TEXT NOT NULL,
  designation TEXT NOT NULL DEFAULT '',
  department TEXT NOT NULL DEFAULT '',
  plant TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '',
  employment_status TEXT NOT NULL DEFAULT 'Active' CHECK (employment_status IN ('Active','Former')),
  joining_date DATE NOT NULL,
  resignation_date DATE,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(company_id, employee_no),
  CHECK (length(trim(full_name)) BETWEEN 1 AND 120),
  CHECK (resignation_date IS NULL OR resignation_date >= joining_date),
  CHECK ((employment_status = 'Active' AND resignation_date IS NULL) OR employment_status = 'Former')
);
CREATE INDEX IF NOT EXISTS ix_hr_employees_company_status ON hr_employees(company_id, employment_status, full_name);
CREATE INDEX IF NOT EXISTS ix_hr_employees_department ON hr_employees(company_id, department);

CREATE TABLE IF NOT EXISTS hr_employment_history (
  id BIGSERIAL PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES app_users(id) ON DELETE RESTRICT,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  employee_no TEXT NOT NULL,
  event_type TEXT NOT NULL CHECK (event_type IN ('JOINED','RESIGNED','REJOINED','COMPANY_CHANGED')),
  event_date DATE NOT NULL,
  designation TEXT NOT NULL DEFAULT '',
  department TEXT NOT NULL DEFAULT '',
  remarks TEXT NOT NULL DEFAULT '',
  recorded_by TEXT NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_hr_employment_history_user ON hr_employment_history(user_id, event_date, id);

CREATE OR REPLACE FUNCTION hr_history_immutable() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'HR employment history is append-only'; END; $$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS hr_history_no_change ON hr_employment_history;
CREATE TRIGGER hr_history_no_change BEFORE UPDATE OR DELETE ON hr_employment_history
  FOR EACH ROW EXECUTE FUNCTION hr_history_immutable();
DROP TRIGGER IF EXISTS hr_history_no_truncate ON hr_employment_history;
CREATE TRIGGER hr_history_no_truncate BEFORE TRUNCATE ON hr_employment_history
  FOR EACH STATEMENT EXECUTE FUNCTION hr_history_immutable();

ALTER TABLE hr_employees ADD COLUMN IF NOT EXISTS date_of_birth DATE;
