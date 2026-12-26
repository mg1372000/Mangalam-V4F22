# Completed-BMR archive database — staged architecture

## Current stage

This branch now contains `archive_store.py`, a separate PostgreSQL connection
helper controlled by `ARCHIVE_DATABASE_URL`. It deliberately has no fallback
to the active database.

**This is connection/configuration groundwork only.** The archive helper is
not yet called by application routes, no archive schema has been installed,
and no existing batch data has been copied, moved, deleted, or redirected.
The active application continues to use its existing PostgreSQL database.

## Target architecture

- Active PostgreSQL: running/hold batches and the operational records currently
  used by production workflows.
- Archive PostgreSQL: completed/verified batches and their complete historical
  relationships, including BMR master/version references, step entries,
  readings, samples, QC results, signatures, corrections and audit history.
- Both databases may initially run on the same office PC/server.
- Later, the archive database may move to a separate office PC by changing
  `ARCHIVE_DATABASE_URL`; the application should not contain a hard-coded
  host name.

Example server environment (use the actual credentials and database names
locally; never commit secrets):

```dotenv
# Existing active database settings remain unchanged.
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=mangalam_production
DB_USER=mangalam_app
DB_PASSWORD=<set-in-server-secret-store>

# Archive database can initially be on the same PC.
ARCHIVE_DATABASE_URL=postgresql://mangalam_archive:<password>@127.0.0.1:5432/mangalam_archive
```

When moved to another office PC, change only the archive DSN host to that
machine's reserved LAN address or DNS name. Use a restricted firewall rule,
VPN/secure network path where appropriate, TLS for traffic across untrusted
networks, and a dedicated least-privilege database account. Do not expose
PostgreSQL directly to the public internet.

## Required implementation stages before production use

1. Design an archive schema and explicit ownership map for every related table.
2. Implement a closure eligibility check; only an authorized, fully completed
   and verified batch can be archived.
3. Copy a complete batch graph using stable original IDs and an idempotent
   archive operation. Never perform a partial move.
4. Verify row counts, foreign-key relationships, key fields and cryptographic
   checksums for the copied record set.
5. Record an archive manifest and transfer status in the active database.
6. Make the archive copy available for historical search and retrieval.
7. Only after recovery/reconciliation tests and explicit approval, prevent
   normal active editing of the archived record. Do not delete the original
   until an independently tested retention/restore policy authorizes that step.
8. Test interrupted transfers, retries, duplicate requests, archive outage,
   backup/restore and later relocation to a second PC.

## PDF policy

PDFs are generated only when an authorized user requests them. The generated
document must be built from the correct retained record version and include
the relevant signatures/corrections. PDF generation must not modify the
underlying historical record. Whether generated PDFs are retained or only
downloaded is a separate policy decision.

## Safety and release status

- No production database was accessed or changed for this groundwork.
- No schema migration or automatic archival job is included.
- No existing BMR, sample, QC, signature or audit record is moved or deleted.
- This feature is not production-ready until archive routing, schema,
  transfer/reconciliation, authorization and recovery tests are implemented
  and executed.
