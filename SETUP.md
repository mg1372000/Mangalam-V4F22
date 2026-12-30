# Setup and upgrade

Python (3.12 in CI) and PostgreSQL 16 (the version tested). The plant install is on Windows.

## Install
1. Create an empty database, by default `mangalam_production`.
2. `python -m pip install -r requirements.txt`
3. Create `.env` in the project folder:
   ```
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=mangalam_production
   DB_USER=postgres
   DB_PASSWORD=your-database-password
   ```
4. `python app.py`, then open `http://localhost:5000`.

Optional: `APP_HOST` (default `0.0.0.0`, reachable from the LAN) and `APP_PORT` (default `5000`).
`SECRET_KEY` is generated and added to `.env` on first start. Never commit `.env`.

Every start applies `schema/*.sql` in numeric order and runs the start-up data routines
(`sections/startup.py`), which can add BMR master versions and master-list names.

## First sign-in
An empty database gets these accounts. Each must change its password at first sign-in.

| User ID | Role | Starter password |
|---|---|---|
| `admin` | Admin | `admin123` |
| `operator` | Production Operator | `operator123` |
| `supervisor` | Production Supervisor | `super123` |
| `qc` | QC Operator | `qc123` |
| `qcsupervisor` | QC Supervisor | `qcsuper123` |

**These passwords are public in this repository. Sign in and change them before anyone else can
reach the server.** Other roles (Manager, QA) are created in User Management.

- New passwords need 8 or more characters with letters and digits.
- A password change signs that user out everywhere; sign in again.
- Signatures use a personal 6-digit MPIN, set after first sign-in. No repeated or sequential digits,
  employee number or 19xx/20xx year pattern. An older 4-digit MPIN must be changed before signing.
- A person can be signed for on a shared PC only after signing in on that browser. After sign-out this
  stays valid for the grace period (Admin setting, 0 to 60 minutes, default 10).
- Quick switch is limited to Admin, supervisors, QC Supervisor, and operators / QC ticked on the duty
  roster. Manager and QA sign in normally.
- Wrong MPIN entries count against the signed-in account. Five lock it for 5 minutes, then 30
  minutes, then 24 hours; an Admin MPIN reset clears the level.
- Idle sign-out defaults to 15 minutes (Admin setting).

## Bulk users
`python tools/make_users_sql.py users.csv` (or `.xlsx`) writes `users_import.sql` with hashed
passwords. Run it in pgAdmin. Columns and allowed roles are described at the top of the script.

## Upgrade
1. Stop the server.
2. Back up with `pg_dump` (or pgAdmin Backup). The in-app export is **not** a full backup.
3. Keep your `.env`; replace the program files with the new version.
4. `python -m pip install -r requirements.txt`
5. Start the server and check the log for errors. Sign in and open a recent BMR and QC sample.

Users are signed out by a password change, and under this version first-login password change is
enforced by the server.

## Security before plant use
The app serves plain HTTP. Put it behind an HTTPS reverse proxy and restrict network access.
See the open items in [CLAUDE.md](CLAUDE.md).

## Load check
`python loadtest.py --url http://<server>:5000 --user supervisor --password <password> --users 10 --seconds 60`
Use an account that has already changed its starter password.
