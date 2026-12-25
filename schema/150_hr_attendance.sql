-- SECTION: HR attendance FILE VERSION: 1.0
-- Attendance entries and Excel import batches remain Pending until HR/Admin review.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS hr_attendance_imports (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  filename TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'Pending Review' CHECK (status IN ('Pending Review','Approved','Rejected','Partially Approved')),
  total_rows INTEGER NOT NULL DEFAULT 0,
  accepted_rows INTEGER NOT NULL DEFAULT 0,
  error_rows INTEGER NOT NULL DEFAULT 0,
  uploaded_by TEXT NOT NULL,
  uploaded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  reviewed_by TEXT,
  reviewed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS hr_attendance (
  id BIGSERIAL PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  attendance_date DATE NOT NULL,
  shift_id BIGINT REFERENCES hr_shifts(id) ON DELETE RESTRICT,
  check_in TIMESTAMPTZ,
  check_out TIMESTAMPTZ,
  attendance_status TEXT NOT NULL CHECK (attendance_status IN ('Present','Absent','Half Day','Leave','Weekly Off','Holiday')),
  work_hours NUMERIC(7,2) NOT NULL DEFAULT 0 CHECK (work_hours >= 0 AND work_hours <= 24),
  source TEXT NOT NULL CHECK (source IN ('Manual','Excel')),
  approval_status TEXT NOT NULL DEFAULT 'Pending' CHECK (approval_status IN ('Pending','Approved','Rejected')),
  import_id BIGINT REFERENCES hr_attendance_imports(id) ON DELETE RESTRICT,
  remarks TEXT NOT NULL DEFAULT '',
  entered_by TEXT NOT NULL,
  entered_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  reviewed_by TEXT,
  reviewed_at TIMESTAMPTZ,
  review_remarks TEXT NOT NULL DEFAULT '',
  UNIQUE(user_id,attendance_date),
  CHECK (check_out IS NULL OR check_in IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS ix_hr_attendance_company_date ON hr_attendance(company_id,attendance_date,approval_status);
CREATE INDEX IF NOT EXISTS ix_hr_attendance_user_date ON hr_attendance(user_id,attendance_date DESC);

CREATE TABLE IF NOT EXISTS hr_attendance_import_errors (
  id BIGSERIAL PRIMARY KEY,
  import_id BIGINT NOT NULL REFERENCES hr_attendance_imports(id) ON DELETE RESTRICT,
  row_no INTEGER NOT NULL,
  raw_data JSONB NOT NULL DEFAULT '{}'::jsonb,
  error TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_hr_attendance_import_errors ON hr_attendance_import_errors(import_id,row_no);
