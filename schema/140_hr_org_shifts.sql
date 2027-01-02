-- SECTION: HR organisation and shifts FILE VERSION: 1.0
-- Company-scoped organisation, reporting hierarchy, holidays, policies and shift/rotation masters.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS hr_departments (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  parent_id BIGINT REFERENCES hr_departments(id) ON DELETE RESTRICT,
  name TEXT NOT NULL,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (length(trim(name)) BETWEEN 1 AND 100)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_hr_department_root ON hr_departments(company_id,lower(name)) WHERE parent_id IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_hr_department_child ON hr_departments(company_id,parent_id,lower(name)) WHERE parent_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_hr_departments_company ON hr_departments(company_id,active);

CREATE TABLE IF NOT EXISTS hr_designations (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  name TEXT NOT NULL,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(company_id,name),
  CHECK (length(trim(name)) BETWEEN 1 AND 100)
);

ALTER TABLE hr_employees ADD COLUMN IF NOT EXISTS department_id BIGINT REFERENCES hr_departments(id) ON DELETE RESTRICT;
ALTER TABLE hr_employees ADD COLUMN IF NOT EXISTS designation_id BIGINT REFERENCES hr_designations(id) ON DELETE RESTRICT;
ALTER TABLE hr_employees ADD COLUMN IF NOT EXISTS reports_to_user_id TEXT REFERENCES hr_employees(user_id) ON DELETE RESTRICT;

CREATE OR REPLACE FUNCTION hr_reporting_same_company() RETURNS trigger AS $$
DECLARE manager_company BIGINT;
BEGIN
  IF NEW.reports_to_user_id IS NULL THEN RETURN NEW; END IF;
  SELECT company_id INTO manager_company FROM hr_employees WHERE user_id=NEW.reports_to_user_id;
  IF manager_company IS NULL OR manager_company <> NEW.company_id THEN
    RAISE EXCEPTION 'Reporting manager must belong to the same company';
  END IF;
  IF NEW.reports_to_user_id = NEW.user_id THEN
    RAISE EXCEPTION 'Employee cannot report to themselves';
  END IF;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS hr_reporting_company_guard ON hr_employees;
CREATE TRIGGER hr_reporting_company_guard BEFORE INSERT OR UPDATE OF company_id,reports_to_user_id ON hr_employees
  FOR EACH ROW EXECUTE FUNCTION hr_reporting_same_company();

CREATE TABLE IF NOT EXISTS hr_company_holidays (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  holiday_date DATE NOT NULL,
  name TEXT NOT NULL,
  holiday_type TEXT NOT NULL DEFAULT 'Public' CHECK (holiday_type IN ('Public','Company','Optional')),
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(company_id,holiday_date),
  CHECK (length(trim(name)) BETWEEN 1 AND 160)
);

CREATE TABLE IF NOT EXISTS hr_company_policies (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  effective_from DATE NOT NULL,
  expires_on DATE,
  acknowledgement_required BOOLEAN NOT NULL DEFAULT FALSE,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (expires_on IS NULL OR expires_on >= effective_from)
);

CREATE TABLE IF NOT EXISTS hr_shifts (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  code TEXT NOT NULL,
  name TEXT NOT NULL,
  start_time TIME NOT NULL,
  end_time TIME NOT NULL,
  break_minutes INTEGER NOT NULL DEFAULT 0 CHECK (break_minutes BETWEEN 0 AND 720),
  crosses_midnight BOOLEAN NOT NULL DEFAULT FALSE,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(company_id,code),
  CHECK (start_time <> end_time)
);

CREATE TABLE IF NOT EXISTS hr_shift_assignments (
  id BIGSERIAL PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  shift_id BIGINT NOT NULL REFERENCES hr_shifts(id) ON DELETE RESTRICT,
  effective_from DATE NOT NULL,
  effective_to DATE,
  assigned_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (effective_to IS NULL OR effective_to >= effective_from)
);
CREATE INDEX IF NOT EXISTS ix_hr_shift_assignments_user ON hr_shift_assignments(user_id,effective_from DESC);

CREATE TABLE IF NOT EXISTS hr_shift_rotation_patterns (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  name TEXT NOT NULL,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(company_id,name)
);
CREATE TABLE IF NOT EXISTS hr_shift_rotation_steps (
  id BIGSERIAL PRIMARY KEY,
  pattern_id BIGINT NOT NULL REFERENCES hr_shift_rotation_patterns(id) ON DELETE CASCADE,
  step_no INTEGER NOT NULL CHECK (step_no > 0),
  shift_id BIGINT NOT NULL REFERENCES hr_shifts(id) ON DELETE RESTRICT,
  days_count INTEGER NOT NULL CHECK (days_count > 0),
  UNIQUE(pattern_id,step_no)
);
CREATE TABLE IF NOT EXISTS hr_employee_rotations (
  user_id TEXT PRIMARY KEY REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  pattern_id BIGINT NOT NULL REFERENCES hr_shift_rotation_patterns(id) ON DELETE RESTRICT,
  start_date DATE NOT NULL,
  assigned_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS hr_employee_weekly_offs (
  user_id TEXT NOT NULL REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  weekday SMALLINT NOT NULL CHECK (weekday BETWEEN 0 AND 6),
  PRIMARY KEY(user_id,weekday)
);
