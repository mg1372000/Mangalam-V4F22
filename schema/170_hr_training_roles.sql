-- SECTION: HR role compatibility  FILE VERSION: 1.0
-- Ensures the database account-role constraint matches core.ROLES.
-- This is deliberately late in schema order so older account migrations cannot
-- restore the pre-HR role list after 010_auth_users.sql has run.
-- Safe to repeat; existing users and role assignments are not changed.

ALTER TABLE app_users DROP CONSTRAINT IF EXISTS app_users_role_check;
ALTER TABLE app_users ADD CONSTRAINT app_users_role_check
  CHECK (role IN (
    'admin',
    'hr',
    'employee',
    'operator',
    'supervisor',
    'qc',
    'qc_supervisor',
    'manager',
    'qa'
  ));
