-- MPIN hardening: six-digit versioning and escalating lockout state.
-- Additive/idempotent only. Existing hashes remain intact and are marked as legacy version 4.
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS mpin_version INTEGER NOT NULL DEFAULT 4;
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS mpin_lock_level INTEGER NOT NULL DEFAULT 0;
ALTER TABLE app_users ALTER COLUMN mpin_version SET DEFAULT 4;
ALTER TABLE app_users ALTER COLUMN mpin_lock_level SET DEFAULT 0;
