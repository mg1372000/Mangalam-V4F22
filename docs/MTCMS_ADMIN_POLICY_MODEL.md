# Admin-controlled MTCMS training policy model

## Ownership
V4F22 stores the versioned Admin policy and emits transactional employee-created events. MTCMS remains the authority for programme catalogues, employee training assignments, attendance, assessments, approval, expiry and qualification decisions. This branch does not pretend to implement the separate MTCMS service.

## Admin API
- `GET /api/mtcms/policies`: list all active, draft and superseded policy versions (Admin session).
- `POST /api/mtcms/policies`: create a draft with `name`, `reason`, `applicability`, `settings` and `rules`.
- `PUT /api/mtcms/policies/{id}`: edit draft only. Active/superseded policies are immutable.
- `POST /api/mtcms/policies/{id}/activate`: activate a draft; the previous active version becomes superseded.

Applicability keys in the policy model: `company`, `department`, `sub_department`, `designation`, `shift`. Each value is a list of names; omitted/empty scopes mean unrestricted for that dimension. The current V4F22 employee record exposes plant, department and designation; company maps to plant. Non-empty `sub_department` and `shift` scopes are rejected by the API and disabled in the UI until the employee source supplies those fields.

Settings: `new_joiners`, `pass_mark`, `max_attempts`, `department_approval`, `qa_approval`, `validity_days`, `reminders_days`, `restrict_until_cleared`.

Each rule maps one stable operation + resource type to an MTCMS `training_programme_id`. Operation names and programme IDs must be agreed with MTCMS/QA; this code does not invent them.

## New joiners
When an app user is created while an active policy has `new_joiners=true`, a PostgreSQL trigger writes the exact policy version and employee profile into `mtcms_policy_outbox` in the same transaction. The integration worker claims events at `GET /api/integrations/mtcms/outbox` and acknowledges delivery at `POST /api/integrations/mtcms/outbox/{id}/ack`. Configure `MTCMS_OUTBOX_TOKEN` as a secret shared only with the worker. Claims older than five minutes can be retried. The worker must be idempotent on outbox event ID.

MTCMS must evaluate the applicability scopes and create the new joiner's assignments. V4F22 does not create duplicate training records or decide whether training is complete.

## Current V4F22 implementation

- Admin Master Data includes a **Training Policy (MTCMS)** screen.
- Admins can create policy drafts, edit drafts, configure applicability/settings, map manufacturing operation/resource pairs to MTCMS programme IDs, and activate drafts with a reason.
- The policy list includes active, draft, and superseded versions so previous policy versions remain reviewable.
- Active and superseded policies remain immutable through the Admin API. Changes require a new draft/version.
- These controls publish V4F22-side policy only; they do not create training assignments, approve employees, or enforce manufacturing access.
- The page and policy API require an Admin session. The integration worker uses its separate bearer secret for outbox operations.

## Safety and audit
- Admin-only policy editing/activation; activation and edits require a reason and are audited.
- Active versions are immutable; changes require a new draft/version.
- Existing employees are not silently changed. MTCMS should run a policy-impact review and create delta assignments under its own rules.
- `restrict_until_cleared` is configuration only until a QA-approved operation map and server-side enforcement rollout are completed.
- No training access restriction is enforced by this policy module yet.
