-- SECTION: HR communications FILE VERSION: 1.0
-- Company or cross-company announcements, acknowledgements and in-app notifications only.
SET TIME ZONE 'Asia/Kolkata';

CREATE TABLE IF NOT EXISTS hr_announcements (
  id BIGSERIAL PRIMARY KEY,
  company_id BIGINT REFERENCES hr_companies(id) ON DELETE RESTRICT,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  department TEXT NOT NULL DEFAULT '',
  plant TEXT NOT NULL DEFAULT '',
  acknowledgement_required BOOLEAN NOT NULL DEFAULT FALSE,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  published_by TEXT NOT NULL,
  published_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_on DATE,
  CHECK (length(trim(title)) BETWEEN 1 AND 180),
  CHECK (expires_on IS NULL OR expires_on>=published_at::date)
);
CREATE INDEX IF NOT EXISTS ix_hr_announcements_audience ON hr_announcements(company_id,active,published_at DESC);

CREATE TABLE IF NOT EXISTS hr_announcement_acknowledgements (
  announcement_id BIGINT NOT NULL REFERENCES hr_announcements(id) ON DELETE RESTRICT,
  user_id TEXT NOT NULL REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  acknowledged_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY(announcement_id,user_id)
);

CREATE TABLE IF NOT EXISTS hr_policy_acknowledgements (
  policy_id BIGINT NOT NULL REFERENCES hr_company_policies(id) ON DELETE RESTRICT,
  user_id TEXT NOT NULL REFERENCES hr_employees(user_id) ON DELETE RESTRICT,
  acknowledged_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY(policy_id,user_id)
);

CREATE TABLE IF NOT EXISTS hr_notifications (
  id BIGSERIAL PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES app_users(id) ON DELETE RESTRICT,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL DEFAULT '',
  ref_type TEXT NOT NULL DEFAULT '',
  ref_id BIGINT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  read_at TIMESTAMPTZ,
  UNIQUE(user_id,kind,ref_type,ref_id)
);
CREATE INDEX IF NOT EXISTS ix_hr_notifications_user ON hr_notifications(user_id,read_at,created_at DESC);
