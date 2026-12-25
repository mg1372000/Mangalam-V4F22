# Admin-controlled MTCMS training policy model

## Ownership
V4F22 stores the versioned Admin policy and emits transactional employee-created events. MTCMS remains the authority for programme catalogues, employee training assignments, attendance, assessments, approval, expiry and qualification decisions. This branch does not pretend to implement the separate MTCMS service.

## Admin API
- `GET /api/mtcms/policies`: list active and draft policies (Admin session).
- `POST /api/mtcms/policies`: create a draft with `name`, `reason`, `applicability`, `settings` and `rules`.
- `PUT /api/mtcms/policies/{id}`: edit draft only. Active/superseded policies are immutable.
- `POST /api/mtcms/policies/{id}/activate`: activate a draft; the previous active version becomes superseded.

Applicability keys: `company`, `department`, `sub_department`, `designation`, `shift`. Each value is a list of names; omitted/empty scopes mean unrestricted for that dimension. The current V4F22 employee master exposes plant, department and designation. Company maps to plant for this integration; sub-department and shift need CMS source fields before they can be populated.

Settings: `new_joiners`, `pass_mark`, `max_attempts`, `department_approval`, `qa_approval`, `validity_days`, `reminders_days`, `restrict_until_cleared`.

Each rule maps one stable operation + resource type to an MTCMS `training_programme_id`. Operation names and programme IDs must be agreed with MTCMS/QA; this code does not invent them.

## New joiners
When an app user is created while an active policy has `new_joiners=true`, a PostgreSQL trigger writes the exact policy version and employee profile into `mtcms_policy_outbox` in the same transaction. The integration worker claims events at `GET /api/integrations/mtcms/outbox` and acknowledges delivery at `POST /api/integrations/mtcms/outbox/{id}/ack`. Configure `MTCMS_OUTBOX_TOKEN` as a secret shared only with the worker. Claims older than five minutes can be retried. The worker must be idempotent on outbox event ID.

MTCMS must evaluate the applicability scopes and create the new joiner's assignments. V4F22 does not create duplicate training records or decide whether training is complete.

## Safety and audit
- Admin-only policy editing/activation; activation and edits require a reason and are audited.
- Active versions are immutable; changes require a new draft/version.
- Existing employees are not silently changed. MTCMS should run a policy-impact review and create delta assignments under its own rules.
- `restrict_until_cleared` is configuration only until a QA-approved operation map and server-side enforcement rollout are completed.
- No training access restriction is enforced by this policy module yet.
