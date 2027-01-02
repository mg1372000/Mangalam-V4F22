-- SECTION: HR Training  FILE VERSION: 1.0
-- Owns: training library, content materials, assessments, employee assignments,
-- common induction programmes and two-stage practical competency approval.
-- Idempotent migration. Training completion and event history are retained; no destructive DDL.

SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS hr_training_courses (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  code TEXT NOT NULL,
  title TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT 'General'
    CHECK (category IN ('Induction','Departmental','Safety','CAPA','SOP','Technical','General','Compliance')),
  description TEXT NOT NULL DEFAULT '',
  version_no INTEGER NOT NULL DEFAULT 1 CHECK (version_no > 0),
  delivery_mode TEXT NOT NULL DEFAULT 'BOTH'
    CHECK (delivery_mode IN ('SELF_PACED','INSTRUCTOR_LED','BOTH')),
  access_mode TEXT NOT NULL DEFAULT 'BOTH'
    CHECK (access_mode IN ('ASSIGNED','SELF_SERVICE','BOTH')),
  mandatory_default BOOLEAN NOT NULL DEFAULT FALSE,
  requires_assessment BOOLEAN NOT NULL DEFAULT TRUE,
  pass_mark NUMERIC(5,2) NOT NULL DEFAULT 70 CHECK (pass_mark BETWEEN 0 AND 100),
  max_attempts INTEGER NOT NULL DEFAULT 3 CHECK (max_attempts BETWEEN 1 AND 10),
  validity_days INTEGER CHECK (validity_days IS NULL OR validity_days BETWEEN 1 AND 3650),
  requires_competency BOOLEAN NOT NULL DEFAULT FALSE,
  status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','PUBLISHED','ARCHIVED')),
  created_by TEXT NOT NULL REFERENCES app_users(id) ON DELETE RESTRICT,
  updated_by TEXT REFERENCES app_users(id) ON DELETE RESTRICT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(company_id, code)
);
CREATE INDEX IF NOT EXISTS ix_hr_training_courses_company_status
  ON hr_training_courses(company_id,status,category,title);

CREATE TABLE IF NOT EXISTS hr_training_materials (
  id BIGSERIAL PRIMARY KEY,
  course_id BIGINT NOT NULL REFERENCES hr_training_courses(id) ON DELETE RESTRICT,
  course_version INTEGER NOT NULL CHECK (course_version > 0),
  title TEXT NOT NULL,
  resource_type TEXT NOT NULL CHECK (resource_type IN ('PDF','VIDEO','LINK','TEXT')),
  source_type TEXT NOT NULL CHECK (source_type IN ('LOCAL','EXTERNAL','INLINE')),
  storage_key TEXT,
  external_url TEXT,
  original_filename TEXT,
  mime_type TEXT,
  file_size BIGINT CHECK (file_size IS NULL OR file_size >= 0),
  sha256 TEXT,
  body TEXT,
  sort_order INTEGER NOT NULL DEFAULT 0,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_by TEXT NOT NULL REFERENCES app_users(id) ON DELETE RESTRICT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (
    (source_type='LOCAL' AND storage_key IS NOT NULL AND external_url IS NULL AND body IS NULL)
    OR (source_type='EXTERNAL' AND external_url IS NOT NULL AND storage_key IS NULL AND body IS NULL)
    OR (source_type='INLINE' AND body IS NOT NULL AND storage_key IS NULL AND external_url IS NULL)
  )
);
CREATE INDEX IF NOT EXISTS ix_hr_training_materials_course_version
  ON hr_training_materials(course_id,course_version,active,sort_order,id);

CREATE TABLE IF NOT EXISTS hr_training_questions (
  id BIGSERIAL PRIMARY KEY,
  course_id BIGINT NOT NULL REFERENCES hr_training_courses(id) ON DELETE RESTRICT,
  course_version INTEGER NOT NULL CHECK (course_version > 0),
  question_text TEXT NOT NULL,
  options JSONB NOT NULL,
  correct_option_index INTEGER NOT NULL CHECK (correct_option_index >= 0),
  points NUMERIC(7,2) NOT NULL DEFAULT 1 CHECK (points > 0),
  sort_order INTEGER NOT NULL DEFAULT 0,
  required BOOLEAN NOT NULL DEFAULT TRUE,
  created_by TEXT NOT NULL REFERENCES app_users(id) ON DELETE RESTRICT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (jsonb_typeof(options)='array' AND jsonb_array_length(options) BETWEEN 2 AND 6)
);
CREATE INDEX IF NOT EXISTS ix_hr_training_questions_course_version
  ON hr_training_questions(course_id,course_version,sort_order,id);

CREATE TABLE IF NOT EXISTS hr_training_induction_programs (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  course_id BIGINT NOT NULL REFERENCES hr_training_courses(id) ON DELETE RESTRICT,
  course_version INTEGER NOT NULL CHECK (course_version > 0),
  title TEXT NOT NULL,
  duration_days INTEGER NOT NULL CHECK (duration_days BETWEEN 1 AND 90),
  day_schedule JSONB NOT NULL DEFAULT '[]'::jsonb,
  assessment_settings JSONB NOT NULL DEFAULT '{}'::jsonb,
  active BOOLEAN NOT NULL DEFAULT FALSE,
  created_by TEXT NOT NULL REFERENCES app_users(id) ON DELETE RESTRICT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (jsonb_typeof(day_schedule)='array'),
  CHECK (jsonb_typeof(assessment_settings)='object')
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_hr_training_active_induction_company
  ON hr_training_induction_programs(company_id) WHERE active=TRUE;

CREATE TABLE IF NOT EXISTS hr_training_assignments (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  course_id BIGINT NOT NULL REFERENCES hr_training_courses(id) ON DELETE RESTRICT,
  course_version INTEGER NOT NULL CHECK (course_version > 0),
  employee_user_id TEXT NOT NULL REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  assignment_group_id TEXT NOT NULL,
  target_scope TEXT NOT NULL CHECK (target_scope IN
    ('INDIVIDUAL','DEPARTMENT','SHIFT','CURRENT_DUTY_ROSTER','SAFETY_PERSONNEL','NEW_JOINER','CAPA','SELF_ENROLLED')),
  scope_value TEXT NOT NULL DEFAULT '',
  context_type TEXT NOT NULL DEFAULT 'GENERAL' CHECK (context_type IN ('GENERAL','CAPA','SAFETY','INDUCTION')),
  context_ref TEXT NOT NULL DEFAULT '',
  induction_program_id BIGINT REFERENCES hr_training_induction_programs(id) ON DELETE RESTRICT,
  assigned_by TEXT NOT NULL REFERENCES app_users(id) ON DELETE RESTRICT,
  due_date DATE,
  mandatory BOOLEAN NOT NULL DEFAULT FALSE,
  status TEXT NOT NULL DEFAULT 'ASSIGNED'
    CHECK (status IN ('ASSIGNED','IN_PROGRESS','COMPLETED','FAILED','WAIVED')),
  assigned_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  started_at TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  expires_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK ((context_type='CAPA' AND length(trim(context_ref))>0) OR context_type<>'CAPA')
);
CREATE INDEX IF NOT EXISTS ix_hr_training_assignments_employee
  ON hr_training_assignments(employee_user_id,status,due_date DESC);
CREATE INDEX IF NOT EXISTS ix_hr_training_assignments_company
  ON hr_training_assignments(company_id,status,due_date);
CREATE INDEX IF NOT EXISTS ix_hr_training_assignments_course
  ON hr_training_assignments(course_id,course_version,assigned_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS uq_hr_training_active_assignment
  ON hr_training_assignments(course_id,employee_user_id)
  WHERE status IN ('ASSIGNED','IN_PROGRESS');

CREATE TABLE IF NOT EXISTS hr_training_attempts (
  id BIGSERIAL PRIMARY KEY,
  assignment_id BIGINT NOT NULL REFERENCES hr_training_assignments(id) ON DELETE RESTRICT,
  attempt_no INTEGER NOT NULL CHECK (attempt_no > 0),
  started_by TEXT NOT NULL REFERENCES app_users(id) ON DELETE RESTRICT,
  status TEXT NOT NULL DEFAULT 'STARTED' CHECK (status IN ('STARTED','SUBMITTED')),
  score NUMERIC(5,2),
  passed BOOLEAN,
  answers JSONB,
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  submitted_at TIMESTAMPTZ,
  UNIQUE(assignment_id,attempt_no),
  CHECK (score IS NULL OR score BETWEEN 0 AND 100),
  CHECK ((status='STARTED' AND submitted_at IS NULL) OR (status='SUBMITTED' AND submitted_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_hr_training_attempts_assignment
  ON hr_training_attempts(assignment_id,attempt_no DESC);

CREATE TABLE IF NOT EXISTS hr_training_competencies (
  id BIGSERIAL PRIMARY KEY,
  assignment_id BIGINT NOT NULL UNIQUE REFERENCES hr_training_assignments(id) ON DELETE RESTRICT,
  employee_user_id TEXT NOT NULL REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  status TEXT NOT NULL DEFAULT 'PENDING_DEPARTMENT'
    CHECK (status IN ('PENDING_DEPARTMENT','PENDING_QA','APPROVED','REJECTED')),
  evidence JSONB NOT NULL DEFAULT '{}'::jsonb,
  requested_by TEXT NOT NULL REFERENCES app_users(id) ON DELETE RESTRICT,
  requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  department_reviewer TEXT REFERENCES app_users(id) ON DELETE RESTRICT,
  department_decision TEXT CHECK (department_decision IN ('APPROVE','REJECT')),
  department_remarks TEXT NOT NULL DEFAULT '',
  department_reviewed_at TIMESTAMPTZ,
  qa_reviewer TEXT REFERENCES app_users(id) ON DELETE RESTRICT,
  qa_decision TEXT CHECK (qa_decision IN ('APPROVE','REJECT')),
  qa_remarks TEXT NOT NULL DEFAULT '',
  qa_reviewed_at TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  CHECK (jsonb_typeof(evidence)='object')
);
CREATE INDEX IF NOT EXISTS ix_hr_training_competencies_status
  ON hr_training_competencies(status,requested_at);

CREATE TABLE IF NOT EXISTS hr_training_assignment_events (
  id BIGSERIAL PRIMARY KEY,
  assignment_id BIGINT NOT NULL REFERENCES hr_training_assignments(id) ON DELETE RESTRICT,
  event_type TEXT NOT NULL,
  actor_user_id TEXT NOT NULL REFERENCES app_users(id) ON DELETE RESTRICT,
  detail JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (jsonb_typeof(detail)='object')
);
CREATE INDEX IF NOT EXISTS ix_hr_training_assignment_events
  ON hr_training_assignment_events(assignment_id,created_at,id);

CREATE OR REPLACE FUNCTION hr_training_event_immutable() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'HR training assignment history is append-only'; END; $$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS hr_training_events_no_change ON hr_training_assignment_events;
CREATE TRIGGER hr_training_events_no_change
  BEFORE UPDATE OR DELETE ON hr_training_assignment_events
  FOR EACH ROW EXECUTE FUNCTION hr_training_event_immutable();
DROP TRIGGER IF EXISTS hr_training_events_no_truncate ON hr_training_assignment_events;
CREATE TRIGGER hr_training_events_no_truncate
  BEFORE TRUNCATE ON hr_training_assignment_events
  FOR EACH STATEMENT EXECUTE FUNCTION hr_training_event_immutable();

CREATE OR REPLACE FUNCTION hr_training_attempts_immutable() RETURNS trigger AS $$
BEGIN
  IF OLD.status='SUBMITTED' THEN RAISE EXCEPTION 'Submitted training attempts are immutable'; END IF;
  IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Training attempts cannot be deleted'; END IF;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS hr_training_submitted_attempts_immutable ON hr_training_attempts;
CREATE TRIGGER hr_training_submitted_attempts_immutable
  BEFORE UPDATE OR DELETE ON hr_training_attempts
  FOR EACH ROW EXECUTE FUNCTION hr_training_attempts_immutable();
