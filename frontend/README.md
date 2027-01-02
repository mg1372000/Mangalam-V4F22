# Mangalam frontend workspace prototype

This is an isolated React + TypeScript frontend prototype. It lives beside the existing Flask application and does not replace or edit the current static frontend.

## Purpose

- Prove the workspace-first navigation model.
- Keep Production, HR, Quality, Administration and Management navigation separate.
- Establish the initial visual design tokens and responsive shell.
- Implement the first live HR Training workspace against the existing Flask Training APIs.
- Make module ownership visible before existing workflows are migrated.

## Run locally

Requirements: Node.js 22.12 or newer and npm.

~~~powershell
cd frontend
npm install
npm run dev
~~~

Start the Flask application in a separate terminal first, using a disposable development database. Then open the Vite URL shown in the terminal (normally http://localhost:5173). The Vite server proxies `/api` requests to `http://127.0.0.1:5000` by default; set `MANGALAM_API_PROXY` if Flask is hosted elsewhere.

To run checks and create a production bundle:

~~~powershell
npm run typecheck
npm run build
~~~

## Important limitations

- The workspace shell and non-Training HR pages remain a prototype. The HR Training route is connected to the existing Flask APIs and database.
- The workspace grants in src/modules/registry.ts are demonstration data, not authorization. Flask permissions are authoritative for Training API actions.
- Do not deploy this prototype or point it at production data. Validate against a disposable development/test database only.
- Do not move existing HTML, JavaScript, Flask routes, database tables, BMR/QC workflows, signatures, MPIN or audit behavior into this frontend until the API, security and regression plans are approved.
- The production backend remains the authority for identity, permissions and every protected action.

## Intended migration

The eventual frontend will be served under the existing application origin after authentication, CSRF/session behavior, route fallback, static asset paths and deployment are verified. Existing screens will be moved one workflow at a time, with the old screen retained until the replacement passes regression testing.