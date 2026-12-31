# Completed-BMR archive database

## Implemented architecture

The application keeps the active PostgreSQL database as the operational source of truth and writes a finally released snapshot to a separately configured PostgreSQL archive database.

- `archive_store.py` opens the archive connection using `ARCHIVE_DATABASE_URL`. There is no fallback to the active database.
- `schema/150_archive.sql` adds an idempotent transfer outbox to the active database. It is applied by the normal application schema loader on the next application startup; it does not copy or delete batch records.
- `archive_schema.sql` creates the archive manifest, immutable revision snapshots and transfer event tables. Run it manually against the archive database only.
- `sections/archive.py` transfers a batch after successful supervisor verification, supports retries, exposes historical read APIs and generates PDFs on demand.
- The archive transfer is a separate-database operation, not a distributed atomic transaction. The active outbox records pending/failed work and allows safe retry.

## Eligibility and record coverage

Only batches in `Released` status are eligible. A Verified batch can still be edited in the active application; automatic transfer therefore runs only after the final release request has committed and normal BMR edits are locked. A failed archive connection/schema leaves the active BMR untouched and the outbox retryable.

Each snapshot includes the batch row and its known linked records:
- BMR execution data, referenced master version and process metadata
- Temperature/process readings, consumption and source-batch trace links
- Samples, sample result history and legacy QC result rows
- Material transactions, request IDs and alerts associated with the batch
- Audit-log rows whose free-text detail contains the batch number (these are marked as matches because the source audit table has no batch foreign key)

The archive payload is stored as JSONB with a SHA-256 checksum. A read-after-write checksum check verifies the stored payload. Identical retries do not create duplicate revisions. A changed snapshot creates a new immutable revision; earlier revisions remain available. Post-release QC sample receipt, result, decision and correction operations automatically refresh the released batch snapshot as a new revision. No source rows are deleted.

## Configuration and installation

Create a dedicated archive database and least-privilege account. Do not expose PostgreSQL directly to the public internet. Restrict network access to the application server, use TLS on untrusted networks, and store the DSN in the server's secret/environment configuration, never in Git.

Example:

```dotenv
ARCHIVE_DATABASE_URL=postgresql://mangalam_archive:<password>@127.0.0.1:5432/mangalam_archive
```

Initially the archive can run on the same PC as the active database. To move it to another office PC later, change only the hostname in `ARCHIVE_DATABASE_URL` to the reserved LAN address or DNS name of that PC.

Install the archive schema explicitly (replace the DSN with the real secret; do not put it in shell history on a shared machine):

```bash
psql "$ARCHIVE_DATABASE_URL" -v ON_ERROR_STOP=1 -f archive_schema.sql
```

The active outbox migration is included in `schema/150_archive.sql`; it runs through the existing application startup migration mechanism when the application is next started. It has not been run against production by this implementation work.

## API workflow

All endpoints require an authenticated session. Operator access is limited by the operator's configured process access.

- `GET /api/archive?q=&limit=20&offset=0` — search archived batches.
- `GET /api/archive/<batch_no>` — retrieve the latest archived batch and linked records.
- `GET /api/archive/<batch_no>/revisions` — list immutable revisions.
- `GET /api/archive/<batch_no>/revisions/<revision>` — retrieve one historical revision.
- `GET /api/archive/<batch_no>/print` — the latest snapshot in the same shape as the live screens. The BMR Archive button **Print / save as PDF** uses it to print with the normal BMR layout (choose “Save as PDF” in the print window). Source-batch panels, sample history, audit matches and material transactions are not on this printout.
- `GET /api/archive/<batch_no>/pdf` — generate and download a PDF from the selected latest snapshot on request; no PDF is generated during transfer.
- `GET /api/archive/jobs` — Admin/Supervisor view of pending, failed, processing and completed transfer jobs.
- `POST /api/archive/<batch_no>/transfer` — Admin/Supervisor retry for one eligible batch.
- `POST /api/archive/retry` — Admin/Supervisor retry for pending, failed or stale processing jobs (up to 100 per request).

The `/pdf` endpoint is a raw data dump of the snapshot and is no longer linked from the page. A PDF is generated in memory only when requested. It includes the batch summary, BMR master/execution data, QC sample/history data, readings, consumption, source links and related records. PDF generation does not modify the archive snapshot. The generated PDF is not automatically stored; the user downloads it. If permanent retention of generated PDFs is required, configure a separately approved document-retention store and policy.

## Automated tests

Run the database-free automated tests:

```bash
python -m unittest discover -s tests -p 'test_archive*.py' -v
```

They cover stable/changed checksums, append-only revision decisions, PostgreSQL value normalization, fail-closed archive configuration, transfer success/failure state handling, historical retrieval response and on-demand PDF generation.

The `.github/workflows/archive-tests.yml` workflow runs this suite on pushes and pull requests targeting `p0-sample-management`.


### Current execution evidence

GitHub Actions run `52041432111` completed successfully on commit
`66e23a636feb85c847e77ca6b87f079f37d29afe`: the archive UI JavaScript syntax
check passed and all 13 archive unit tests passed. The P0 Cloud Verification
workflow run `52041432103` also passed its source compile and session-security
job. Its broader PostgreSQL API and Chromium regression jobs were still
running when this note was written; check the run before release approval.

The current test file does not substitute for integration acceptance. Before production use, test with two disposable PostgreSQL databases:
1. Released batch with all dependent BMR/QC/history rows transfers and counts/checksum reconcile.
2. Duplicate transfer is idempotent; changed source snapshot creates a new revision.
3. Archive outage or missing archive schema leaves a retryable outbox entry and preserves the active batch.
4. Interrupted/stale processing job is retried.
5. Historical retrieval enforces operator process permissions.
6. PDF opens and contains the expected signatures, QC and correction history.
7. Backup/restore the archive database and repeat retrieval.
8. Relocate the archive to a second PC by changing only the DSN.

## Safety and current limits

- No production database was accessed or changed by this implementation.
- No live migration, transfer, deployment or production test has been run.
- Original active BMR, QC, sample, signature and audit records are retained; no automatic deletion or active-to-archive cutover is implemented.
- A dedicated **BMR Archive** page is now included in the application navigation for all roles; server-side process access is enforced. The normal Batch / BMR active list remains separate and is not mixed with archive rows.
- Transfer and PDF features must pass the disposable-database integration checks and a security review before production activation.
