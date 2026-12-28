-- SECTION: Unified sample integrity
-- Additive/idempotent. Existing sample IDs, A.R. numbers, results and history are preserved.
ALTER TABLE samples ADD COLUMN IF NOT EXISTS spec_snapshot JSONB;
CREATE INDEX IF NOT EXISTS ix_samples_sample_no ON samples (sample_no);
