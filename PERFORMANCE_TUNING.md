# Mangalam performance tuning

## PostgreSQL connection pool

The application uses a process-local Psycopg 3 connection pool by default.

Environment settings:

- `DB_POOL_ENABLED=1` enables pooling (default).
- `DB_POOL_MIN_SIZE=1` minimum connections per application process.
- `DB_POOL_MAX_SIZE=10` maximum connections per application process.
- `DB_POOL_TIMEOUT=10` seconds to wait for a pooled connection.

Set `DB_POOL_ENABLED=0` to fall back to direct connections during diagnosis or rollback.

Pool sizing must be coordinated with the PostgreSQL `max_connections` limit and the number of application worker processes. The total possible connections are approximately:

`DB_POOL_MAX_SIZE × application_processes`

Do not increase the pool limit without checking database capacity. Keep credentials in the server environment, not in source control.

## Query optimization

The transfer-pool query now aggregates material already consumed by all candidate source batches in one grouped SQL query instead of issuing one additional query per batch. This preserves the existing rule that cancelled destination batches are excluded.

Dashboard alert refresh now respects the existing 15-second refresh throttle rather than forcing a full refresh on every state request. Within a refresh, latest sample and latest temperature-reading data for all running batches are fetched in two set-based queries instead of two queries per running batch. Alert rules and due-time calculations are unchanged.

Existing schema indexes already cover batch sample lookup, temperature readings by batch/time, and batch-source lookup. No database migration is included in this optimization batch.

## Validation still required

- Run the complete PostgreSQL API and browser regression suites.
- Run the focused transfer-pool unit tests.
- Benchmark before/after with the same disposable dataset and user concurrency.
- Observe connection count, pool wait time, CPU, RAM, query latency and P95 API latency.
- Confirm no manufacturing data, historical BMR, QC or sample records are modified.

No production migration or deployment is part of this change.
