-- SECTION: MPIN e-signature, QA role    FILE VERSION: 1.0
-- 4-digit MPIN per user (stored as a hash, never readable), lockout counters, QA role.
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS mpin_hash TEXT;
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS mpin_fails INT NOT NULL DEFAULT 0;
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS mpin_lock_until TIMESTAMPTZ;
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS mpin_set_at TIMESTAMPTZ;
ALTER TABLE app_users DROP CONSTRAINT IF EXISTS app_users_role_check;
ALTER TABLE app_users ADD CONSTRAINT app_users_role_check
  CHECK (role IN ('admin','operator','supervisor','qc','qc_supervisor','manager','qa'));
