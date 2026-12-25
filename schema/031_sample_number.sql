-- SECTION: QC sample numbering
-- Safe, additive and idempotent. Existing sample IDs and history are never rewritten.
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
    COALESCE((SELECT MAX(id) FROM samples), 1)
  ),
  TRUE
);

ALTER TABLE samples
  ALTER COLUMN sample_no SET DEFAULT ('SMP-' || lpad(nextval('sample_number_seq')::text, 8, '0'));
ALTER TABLE samples ALTER COLUMN sample_no SET NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS ux_samples_sample_no ON samples (sample_no);
