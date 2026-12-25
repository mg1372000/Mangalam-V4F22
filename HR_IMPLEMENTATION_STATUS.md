# Mangalam V4F22 — HR implementation status

**Branch:** `hr-analysis`  
**Repository:** `mg1372000/Mangalam-V4F22`  
**Status:** IN PROGRESS — NOT READY FOR RELEASE REVIEW  
**Scope:** HR implementation only; existing production modules are to remain intact.

## Confirmed requirements implemented in the branch

- Separate employee designation/job title from application role/permissions in profile, account creation, employee register and profile-edit UI.
- One current company per employee; company-specific employee ID sequences; maximum five companies.
- Create an individual employee login or link an existing production login without changing its application role.
- Former employee history, resignation/rejoining, login disablement on resignation, session revocation, and forced password change on rejoining.
- Company-scoped departments/sub-departments, designations, reporting hierarchy, holidays, policies, shifts, night shifts, rotations and weekly offs.
- HR/Admin-only manual attendance and Excel upload; downloadable standard template; common machine-export header aliases and explicit column mapping; pending review; corrections return records to Pending.
- Company-specific leave types and balances; configurable Manager/Role/User sequential approvals; half-day, Comp Off, carry-forward, encashment, calendar and reports.
- Employee self-service for linked employee accounts across production roles; manager team dashboard; HR dashboard.
- Company-specific, department/plant-targeted and cross-company announcements; employee/policy acknowledgement; in-app notifications and birthday/work-anniversary reminders. No email notifications.
- Existing overtime calculation, request, approval/rejection and audit workflow preserved. HR shift/attendance context is stored separately and displayed as advisory context only.
- HR and Employee application roles are restricted to HR APIs and the existing overtime endpoints. All linked employee accounts are restricted to configured company-network CIDRs.

## Important deployment configuration

- Set `HR_ALLOWED_CIDRS` to the actual approved company LAN/VPN CIDR ranges. It is intentionally fail-closed when missing. Do not use guessed ranges.
- Attendance-machine import supports common header names and a user-supplied column map. A sample export from each actual device is still needed to validate and add any vendor-specific mapping.
- Existing production accounts must be linked to HR employee records before the company-network restriction can apply to those accounts.

## Validation still outstanding

- No PostgreSQL HR migration, runtime API, or browser test has been run in this work session.
- No test result is being reported as passed.
- Run all HR migrations twice against a disposable PostgreSQL database; then run the checks listed in `TESTING.md`.
- Browser checks remain required at 375, 768, 1024 and 1400 px.
- Verify existing production, BMR, QC, MPIN, electronic-signature, audit and overtime regression suites.
- Review generated schema, role restrictions, company isolation, Excel import error handling and all approval paths before release.

## Repository safety

- All HR work is scoped to `hr-analysis`.
- `main` has not been modified or merged.
- No deployment has been performed.
