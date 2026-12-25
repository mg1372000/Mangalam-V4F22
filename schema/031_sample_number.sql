-- SECTION: QC sample numbering
-- Safe, additive and idempotent. Existing sample IDs and history are never rewritten.
-- Columns already consumed by the QC API and rename cascade; add safely for older databases.
ALTER TABLE samples ADD COLUMN IF NOT EXISTS purpose TEXT NOT NULL DEFAULT '';
ALTER TABLE samples ADD COLUMN IF NOT EXISTS spec_info BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE samples ADD COLUMN IF NOT EXISTS extra JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE samples ADD COLUMN IF NOT EXISTS sample_no TEXT;

-- Backfill old records deterministically from their immutable numeric IDs.
UPDATE samples
SET sample_no = 'SMP-' || lpad(id::text, 8, '0')
WHERE sample_no IS NULL OR sample_no = '';

-- Keep the allocator ahead of both the existing records and any prior allocations.
CREATE SEQUENCE IF NOT EXISTS sample_number_seq;
SELECT setval(
  'sample_number_seq',
  GREATEST(
    (SELECT last_value FROM sample_number_seq),
    COALESCE((SELECT MAX(id) FROM samples), 1),
    COALESCE((
      SELECT MAX((substring(sample_no FROM '^SMP-([0-9]+)

ALTER TABLE samples
  ALTER COLUMN sample_no SET DEFAULT ('SMP-' || lpad(nextval('sample_number_seq')::text, 8, '0'));
ALTER TABLE samples ALTER COLUMN sample_no SET NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS ux_samples_sample_no ON samples (sample_no);
))::bigint)
      FROM samples
      WHERE sample_no ~ '^SMP-[0-9]+

ALTER TABLE samples
  ALTER COLUMN sample_no SET DEFAULT ('SMP-' || lpad(nextval('sample_number_seq')::text, 8, '0'));
ALTER TABLE samples ALTER COLUMN sample_no SET NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS ux_samples_sample_no ON samples (sample_no);

    ), 1)
  ),
  (SELECT is_called FROM sample_number_seq)
    OR EXISTS (SELECT 1 FROM samples)
);

ALTER TABLE samples
  ALTER COLUMN sample_no SET DEFAULT ('SMP-' || lpad(nextval('sample_number_seq')::text, 8, '0'));
ALTER TABLE samples ALTER COLUMN sample_no SET NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS ux_samples_sample_no ON samples (sample_no);
