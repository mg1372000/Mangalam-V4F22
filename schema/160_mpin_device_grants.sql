-- MPIN signing grace: browser-scoped, time-limited authorization after logout.
-- Additive and idempotent. Existing users, sessions, MPIN hashes and signatures are preserved.
ALTER TABLE app_sessions ADD COLUMN IF NOT EXISTS device_hash TEXT;

CREATE INDEX IF NOT EXISTS ix_sessions_device_uid_seen
  ON app_sessions (device_hash, uid, last_seen);

CREATE TABLE IF NOT EXISTS mpin_device_grants (
  device_hash  TEXT NOT NULL,
  user_id      TEXT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  activated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at   TIMESTAMPTZ,
  PRIMARY KEY (device_hash, user_id)
);

CREATE INDEX IF NOT EXISTS ix_mpin_device_grants_expiry
  ON mpin_device_grants (device_hash, expires_at);

INSERT INTO app_settings (key, value, updated_by)
VALUES ('mpin.grace_minutes', '10', 'system')
ON CONFLICT (key) DO NOTHING;
