# Mangalam frontend architecture proposal

Status: experimental modular workspace prototype; first HR Training route integrated  
Branch: frontend/modular-workspace  
Baseline: main at ebc073795319b5b5d7bc5c108d92a148d2930205

## 1. Current-state audit (main branch)

The current application is a Flask + PostgreSQL system. Its production frontend is a static HTML application under static/, not a React application.

Observed in static/index.html:
- One main HTML entry contains login, the global shell and multiple page sections.
- The same navigation contains Production functions, Quality entry points, Overtime and User Management.
- The page loads a sequential set of JavaScript files, including session handling, dashboards/BMR, QC/admin, equipment/area logic, profile/overtime/users, print/handover, BMR master, MPIN, master data, sample pages and archive.
- CSS is layered through static/css/app.css, theme.css and direction-02.css.
- The root has no existing package.json; the current Python dependencies are maintained through requirements.txt.

This is a useful operational baseline, but it is not yet a clean module-oriented frontend. The new app therefore starts beside the existing frontend and does not replace it.

## 2. Architectural decision

Use a **modular monolith frontend** as the default target.

One application, one authenticated origin and one release pipeline can still provide multiple departmental workspaces. Each workspace owns its routes, page composition, navigation, screens, forms and feature-specific UI state. Shared UI components and platform services are consumed through explicit shared contracts.

Do not begin with microfrontends. They introduce independent deployments, runtime composition, version coordination and cross-app integration overhead that are not justified before the module boundaries and API contracts are stable.

Initial technology direction:
- React 19 + TypeScript for typed reusable interfaces.
- Vite 8 for development and static production builds.
- React Router 8 for workspace routes and nested navigation.
- A small shared design system using accessible primitives and Mangalam design tokens.
- TanStack Query for server-state caching and mutations when API integration starts.
- React Hook Form + Zod for complex forms and validation when form migration starts.
- TanStack Table for data-heavy tables; add virtualization only where measured row counts require it.
- Playwright for end-to-end and browser-layout regression.

React, TypeScript, Vite and React Router are installed in the isolated frontend package. TanStack Query, React Hook Form, Zod and TanStack Table remain candidates for later migration work.

## 3. Workspace ownership

### Production
Owns batch execution, e-BMR, reactor/Column/Flaker operations, production handover, raw-material usage, sample dispatch and production reports.

### HR
Owns employee master and employment history, organization structure, shifts and rosters, attendance, leave, training, overtime and payroll.

The existing overtime request/calculation/approval behavior must be preserved. Its UI ownership can move to HR only after tracing its current data model, API routes, user roles and dependencies. Do not rewrite the calculation or approval process as part of the shell work.

### Quality
Owns sample receipt, sample identity after receipt, test execution, result history, specifications, QC approval/rejection, correction and QC reporting.

Production may create a sample dispatch/request. Quality owns receipt, testing and final quality disposition. The modules communicate through APIs; neither UI module directly imports the other's business logic.

### Administration
Owns user lifecycle, role assignment, module grants, access policies and shared platform configuration. It does not own departmental transactions.

### Management
Provides read-only cross-module dashboards and reports for explicitly authorized users. A management screen must not silently acquire write privileges in the underlying HR, Production or Quality modules.

## 4. Shared platform services

Only cross-cutting capabilities belong in shared/platform code:
- Authentication and session lifecycle.
- Server-issued module grants and action-level permissions.
- Notifications and a personal task inbox.
- Document/file access.
- Audit event presentation and correlation IDs.
- Global search, user profile and application preferences.
- Shared design-system components and API transport.

A shared component is not a reason to share business rules. The shared layer must not become a miscellaneous location for HR or Production domain logic.

## 5. Navigation and access behavior

Use a hybrid entry experience:
- If a user has exactly one permitted workspace, open that workspace directly after login.
- If a user has multiple permitted workspaces, open a personal home with a workspace switcher.
- Display only workspaces returned as authorized by the backend.
- Every workspace owns its own sidebar/menu.
- Global notifications may aggregate assignments, but selecting an item opens the owning module.
- A manager's cross-module view is read-only unless an explicit permission and owning-module workflow allow an action.

The prototype's demoGrantedWorkspaces is static presentation data only. It must be replaced with a server-provided grant response. Frontend hiding is never an authorization control.

## 6. API and security boundaries

Keep Flask and PostgreSQL initially. The frontend must call APIs; it must never connect directly to PostgreSQL.

Prefer module-prefixed API contracts over a single mixed endpoint surface, for example:
- /api/production/...
- /api/hr/...
- /api/quality/...
- /api/admin/...
- /api/management/...

A shared typed API transport can handle session credentials, CSRF protection, error normalization, request/correlation IDs and safe retry rules. Module-specific API clients own their endpoint types and domain DTOs.

The backend remains authoritative for all permissions. Preserve current authentication, mandatory password change, session revocation, MPIN, electronic-signature, BMR approval and append-only audit semantics. No security behavior is changed in this branch.

Cross-module examples:
- Production asks HR for an authorized training/competency eligibility result; it does not read payroll or mutate employee training records.
- Production dispatches a sample to Quality; only Quality can enter or approve test results.
- Management reads authorized summaries; it does not write directly into source modules.

## 7. Migration strategy

1. Inventory current pages, navigation, JavaScript entry points, API routes, roles and database ownership.
2. Confirm module ownership with HR, Production, QC and Admin stakeholders.
3. Freeze shared design tokens and reusable controls.
4. Introduce the new app in parallel; do not replace the current static/index.html.
5. Migrate low-risk read-only pages first, followed by controlled workflows.
6. Migrate high-risk BMR, QC, MPIN, signature and audit screens only with explicit regression coverage.
7. Keep each old page available until the new page passes role, API, data-integrity and browser tests.
8. Integrate the new frontend with Flask under the same origin only after session, CSRF, deep-link fallback and asset-path tests pass.

## 8. Acceptance criteria

- HR menus never appear in Production navigation and Production menus never appear in HR navigation.
- QC owns test results and quality disposition.
- Each user sees only workspaces and actions granted by the server.
- Direct URL/API access is rejected server-side when not authorized.
- No duplicate employee, sample, batch or quality master is introduced to support the new UI.
- Existing BMR, QC, MPIN, e-signature, audit, overtime and session behavior remains unchanged during shell development.
- Responsive verification at 375, 768, 1024 and 1400 CSS pixels.
- Keyboard navigation, focus visibility, labels, error messages and accessible status announcements are tested.
- New frontend build, typecheck and browser suite pass before any merge/release proposal.

## 9. Branch and integration safeguards

This branch was created from the verified main baseline only. It does not merge or rewrite feature/mtcms-integration, hr-analysis, p0-sample-management or any other workstream.

Existing open integration work remains untouched. The HR analysis branch is reference-only under the current project arrangement. Before any later merge, compare its current head and all other workstream heads again; do not infer that this prototype already contains their changes.

No Production, QC, BMR, MPIN, e-signature, overtime or live operational workflow is changed by the Training UI. The branch does contain the previously implemented HR/Training backend, additive role compatibility migration, and disposable PostgreSQL regression suite. The new UI is not mounted into the existing Flask-served static production application and has not been deployed.