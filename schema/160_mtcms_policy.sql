-- MTCMS Admin policy model. Idempotent; policy versions are retained.
CREATE TABLE IF NOT EXISTS mtcms_training_policies (
  id BIGSERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active','superseded')),
  created_by TEXT NOT NULL,
  reason TEXT NOT NULL,
  applicability JSONB NOT NULL DEFAULT '{}'::jsonb,
  settings JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  effective_at TIMESTAMPTZ,
  activation_reason TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_mtcms_one_active_policy
  ON mtcms_training_policies ((status)) WHERE status='active';
CREATE TABLE IF NOT EXISTS mtcms_training_policy_rules (
  id BIGSERIAL PRIMARY KEY,
  policy_id BIGINT NOT NULL REFERENCES mtcms_training_policies(id),
  operation TEXT NOT NULL,
  resource_type TEXT NOT NULL CHECK (resource_type IN ('reactor','column','flaker','batch','sample','qc','bmr')),
  training_programme_id TEXT NOT NULL,
  mandatory BOOLEAN NOT NULL DEFAULT TRUE,
  UNIQUE (policy_id, operation, resource_type)
);
CREATE INDEX IF NOT EXISTS ix_mtcms_policy_rules_policy ON mtcms_training_policy_rules(policy_id);
CREATE TABLE IF NOT EXISTS mtcms_policy_outbox (
  id BIGSERIAL PRIMARY KEY,
  employee_id TEXT NOT NULL,
  policy_id BIGINT NOT NULL REFERENCES mtcms_training_policies(id),
  event_type TEXT NOT NULL DEFAULT 'new_joiner_policy',
  payload JSONB NOT NULL,
  state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','processing','delivered','failed')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  claimed_at TIMESTAMPTZ,
  delivered_at TIMESTAMPTZ,
  last_error TEXT
);
ALTER TABLE mtcms_policy_outbox ADD COLUMN IF NOT EXISTS claimed_at TIMESTAMPTZ;
CREATE INDEX IF NOT EXISTS ix_mtcms_policy_outbox_pending
  ON mtcms_policy_outbox(state, id) WHERE state IN ('pending','failed','processing');

CREATE OR REPLACE FUNCTION mtcms_enqueue_new_joiner_policy() RETURNS trigger AS $$
DECLARE active_policy mtcms_training_policies%ROWTYPE;
BEGIN
  SELECT * INTO active_policy FROM mtcms_training_policies
    WHERE status='active' ORDER BY id DESC LIMIT 1;
  IF NOT FOUND OR COALESCE((active_policy.settings->>'new_joiners')::boolean, TRUE) = FALSE THEN
    RETURN NEW;
  END IF;
  INSERT INTO mtcms_policy_outbox(employee_id, policy_id, payload)
  VALUES (NEW.id, active_policy.id, jsonb_build_object(
    'event_type','new_joiner_policy','employee_id',NEW.id,
    'employee_number',NEW.emp_no,'employee_name',NEW.emp_name,
    'company',NEW.plant,'department',NEW.department,
    'designation',NEW.designation,'policy_id',active_policy.id,
    'policy_name',active_policy.name,'applicability',active_policy.applicability,
    'settings',active_policy.settings
  ));
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_mtcms_new_joiner_policy ON app_users;
CREATE TRIGGER trg_mtcms_new_joiner_policy
  AFTER INSERT ON app_users
  FOR EACH ROW EXECUTE FUNCTION mtcms_enqueue_new_joiner_policy();
