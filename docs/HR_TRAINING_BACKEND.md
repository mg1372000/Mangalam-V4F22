# HR Training backend

Status: Flask backend and React Training workspace integrated on `frontend/modular-workspace`  
Backend: Flask section `sections/training.py`  
HR dependency: `sections/hr.py`  
Database: `schema/130_hr_foundation.sql`, `schema/135_hr_training.sql`, `schema/140_hr_org_shifts.sql`, `schema/170_hr_training_roles.sql`

## Scope implemented

The Training submodule is owned by HR. It uses the HR employee/company master; it does not create a second employee directory.

- Draft training creation, publishing and course-version snapshots.
- Delivery mode: self-paced, instructor-led or both.
- Access mode: assigned, self-service or both.
- Materials: protected local PDF/video upload, external HTTPS video/link, and inline text.
- Assignment audiences: selected employees, department, configured HR shift, current duty roster, safety personnel and CAPA-selected employees.
- Optional or mandatory assignments.
- Self-assessment with server-side answer evaluation, passing score, attempt limit and pass/fail result.
- Practical competency approval: Department Manager first, then QA as a different reviewer.
- Common induction programme with duration, day-wise schedule and assessment settings.
- Automatic common-induction assignment when HR creates/links/rejoins an employee and an active induction programme exists for that company.
- Training history, reports, course validity/expiry and due/overdue reminders.

## Ownership and permissions

- Any active employee with an HR employee record may prepare their own training draft and its content. Only Admin, HR, Manager, Supervisor or QA can publish a course; assignment authority is further restricted by role and audience.
- Admin/HR can manage company training.
- Managers may assign only within their configured department scope or direct reports.
- Supervisors may assign only to users in the current duty roster.
- QA may assign CAPA or Safety training only.
- Learners can see and complete their own assignments.
- A learner cannot submit a practical competency approval.
- Managers can see competency items and training-report aggregates only for their own department, explicitly assigned departments and direct reports. Admin/HR retain company-wide access.
- Department approval requires the authorised Manager/HOD scope. QA approval requires role `qa`, must be a different person from the Department reviewer, and must follow Department approval.
- All module authorization is enforced by Flask APIs. Frontend menu visibility is not a security boundary.

## Current-shift audience boundary

`CURRENT_DUTY_ROSTER` resolves users from the existing `duty_roster` for the current `roster_key()` (Production/QC roster entries) and then matches active HR employee records.

This means **people currently marked on the duty roster**, not independently verified physical presence from an attendance device. Once the HR attendance/punch-in integration is approved and available on this branch, a separate `PRESENT_IN_SHIFT` audience can be added using the approved attendance source.

`SHIFT` uses active `hr_shift_assignments` for the selected HR shift and current date. `SAFETY_PERSONNEL` currently identifies active employees whose department or designation contains “Safety”; confirm the site's Safety role/classification before production rollout.

## API summary

All write requests use JSON and require an authenticated Mangalam session.

| Endpoint | Purpose |
|---|---|
| `GET /api/hr/training/overview` | HR or personal training summary |
| `GET/POST /api/hr/training/courses` | List courses / create draft |
| `POST /api/hr/training/courses/{id}/new-version` | Start a new course version |
| `GET/POST /api/hr/training/courses/{id}/materials` | List/add versioned content |
| `GET /api/hr/training/materials/{id}/download` | Authenticated local file download |
| `POST /api/hr/training/courses/{id}/questions` | Add assessment question to a draft |
| `POST /api/hr/training/courses/{id}/publish` | Publish a validated course version |
| `POST /api/hr/training/courses/{id}/enrol` | Employee self-enrolment when enabled |
| `GET/POST /api/hr/training/assignments` | Assignment register / targeted group assignment |
| `GET /api/hr/training/my` | Current employee's assignments |
| `POST /api/hr/training/assignments/{id}/start` | Start learning |
| `POST /api/hr/training/assignments/{id}/complete` | Complete a course with no assessment |
| `POST /api/hr/training/assignments/{id}/assessment/start` | Start a self-assessment |
| `POST /api/hr/training/attempts/{id}/submit` | Submit answers for server-side marking |
| `GET /api/hr/training/history` | Employee training and event history |
| `GET /api/hr/training/reminders` | Due, overdue and expiry reminders |
| `POST /api/hr/training/assignments/{id}/competency` | Request practical competency review |
| `GET /api/hr/training/competencies?companyId=...` | Competency approval queue; Admin/HR must select a company, Managers are limited to their authorised departments/direct reports, and QA is scoped to its own company |
| `POST /api/hr/training/competencies/{id}/department-review` | Department decision |
| `POST /api/hr/training/competencies/{id}/qa-review` | QA final decision |
| `GET/POST /api/hr/training/induction-programs` | Configure common induction |
| `POST /api/hr/training/induction-programs/{id}/activate` | Activate company induction programme |
| `POST /api/hr/training/induction-programs/{id}/enrol-new-joiners` | Backfill new joiners in a date range |
| `GET /api/hr/training/reports` | Course completion and overdue summary |

### Example assignment

```json
{
  "courseId": 12,
  "target": {
    "scope": "INDIVIDUAL",
    "employeeIds": ["employee01", "employee02"]
  },
  "dueDate": "2027-01-15",
  "mandatory": true,
  "contextType": "CAPA",
  "contextRef": "CAPA-2027-004"
}
```

Supported `target.scope` values: `INDIVIDUAL`, `DEPARTMENT`, `SHIFT`, `CURRENT_DUTY_ROSTER`, `SAFETY_PERSONNEL`, `CAPA`.

### Example induction programme

```json
{
  "companyId": 1,
  "courseId": 12,
  "title": "Common New-Joinee Induction",
  "durationDays": 3,
  "daySchedule": [
    {
      "day": 1,
      "title": "Company and safety induction",
      "description": "Site introduction and essential safety requirements.",
      "topics": ["Company overview", "Emergency procedures"],
      "materialIds": [31]
    },
    {
      "day": 2,
      "title": "Policies and quality basics",
      "topics": ["Code of conduct", "Quality basics"]
    },
    {"day": 3, "title": "Assessment and review"}
  ],
  "assessmentSettings": {
    "requiresAssessment": true,
    "passMark": 70
  },
  "active": true
}
```

When a new HR employee is created, linked or rejoined, the HR transaction calls the Training service. If an active induction programme exists for that employee's company, a mandatory induction assignment is created in the same database transaction.

The learner's `GET /api/hr/training/my` assignment response now includes an `inductionProgram` object for common-induction assignments. It carries the programme title, configured duration, normalized day-wise schedule, topic descriptions, referenced course material IDs and the assessment settings. Material references are validated at programme creation against active materials belonging to the selected published course version. Invalid IDs and incorrectly typed assessment flags are rejected rather than stored.

Assessment starts now lock the parent assignment row before allocating an attempt number. Concurrent starts for the same assignment are serialized so they cannot allocate the same attempt number or exceed the configured maximum through a race.

## Storage and retention

- Default local storage directory: `instance/hr-training`. Production must set `HR_TRAINING_STORAGE_DIR` to a private, backed-up directory outside the public static web root.
- Local PDF limit: 20 MB; local MP4/WebM/MOV video limit: 80 MB.
- External video/link sources must use HTTPS. The application does not fetch external URLs server-side.
- Submitted assessment attempts and assignment events are append-only/immutable at the database layer.
- Training assignment, completion and course references use restrictive foreign keys; there is no delete endpoint for training records.
- Configure backup, malware scanning and retention/expiry policy for the local file directory before production use.

Expiry is calculated from `validity_days` when training is completed. The reminders endpoint computes due/overdue/expiry items at read time; a scheduled email/push notification worker has not yet been implemented.

## Test and validation

Disposable integration suite: `test_hr_training.py`  
CI workflow: `.github/workflows/hr-training-tests.yml`  
Commands:

```bash
python test_hr_training.py
cd frontend
npm run typecheck
npm run build
```

GitHub Actions runs the PostgreSQL integration suite and the frontend typecheck/build on the `frontend/**` branch path. The Vite dev server proxies `/api` to `http://127.0.0.1:5000` by default; override with `MANGALAM_API_PROXY` when Flask runs elsewhere.

The test requires an empty disposable PostgreSQL database, because application startup applies every idempotent schema file and seeds initial test users. `schema/170_hr_training_roles.sql` is the final role-constraint alignment migration; it reconciles the live `app_users_role_check` with `core.ROLES` after older schema migrations. The CI workflow now creates `mangalam_hr_training_ci` explicitly before importing the application. Never point it at production.

The integration suite covers common induction auto-enrolment and learner-visible schedules, assessment answer-key protection and attempt limits (including concurrent starts), Department-then-QA practical approval, protected local PDF access, optional self-service enrolment, and the restriction preventing ordinary employees from publishing training proposals.

## React Training workspace

The React route is mounted at the HR workspace path `training` and connects to these Flask APIs through the Vite `/api` development proxy. It reuses the established per-tab `mpm_tok` session token via the `X-Session` request header; it does not create a second identity/session system.

Available screens include My learning, Course library and draft editor, material upload (PDF/video/text/HTTPS link), question authoring, publish/version controls, self-enrolment, assignment creation/register, learner material access and assessment, common induction day-plan configuration, competency approvals and course reports. HR/Admin company selection, course-owner editing, learner self-enrolment, mandatory password change and re-login after session revocation are included.

The UI only presents actions based on the current role, but the Flask API remains the authorization boundary. A hidden/disabled button is not relied on for security.

## Not yet implemented
- HR attendance/punch-in backend and biometric device integration are not included in this change. Current-shift audience uses the marked duty roster.
- Notification delivery/scheduler (email, in-app push, escalation) is not included; only reminder data is exposed.
- File antivirus scanning, storage replication/object-storage provider and production retention job require infrastructure configuration.
- Instructor-led session attendance/register, trainer calendar and certificate PDF generation are follow-up features.
- The React Training workspace is integrated for the listed APIs, but the broader Employee Directory, Attendance, Leave, Payroll and other HR navigation items remain prototype placeholders.
- CAPA references are stored as external reference strings; no CAPA module/API is changed or assumed.
- Safety audience detection uses department/designation text and must be validated against the approved employee master classification.

No Production, QC, BMR, MPIN, e-signature, audit or overtime business workflow is changed by the Training backend implementation.
