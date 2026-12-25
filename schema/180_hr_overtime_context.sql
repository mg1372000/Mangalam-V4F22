-- SECTION: HR overtime context FILE VERSION: 1.0
-- Read-only supporting HR snapshots for the existing overtime workflow. Does not change overtime decisions or calculations.
CREATE TABLE IF NOT EXISTS hr_overtime_context (
  ot_request_id BIGINT PRIMARY KEY REFERENCES ot_requests(id) ON DELETE RESTRICT,
  user_id TEXT NOT NULL REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  company_id BIGINT NOT NULL REFERENCES hr_companies(id) ON DELETE RESTRICT,
  ot_date DATE NOT NULL,
  shift_id BIGINT REFERENCES hr_shifts(id) ON DELETE RESTRICT,
  attendance_id BIGINT REFERENCES hr_attendance(id) ON DELETE RESTRICT,
  shift_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
  attendance_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
  captured_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_hr_overtime_context_user_date ON hr_overtime_context(user_id,ot_date);
