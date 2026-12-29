-- SECTION: Unified send-sample workflow
-- Additive migration. Preserve all historical samples, sample numbers, A.R. numbers and QC results.
ALTER TABLE samples ALTER COLUMN batch_no DROP NOT NULL;
ALTER TABLE samples ADD COLUMN IF NOT EXISTS sample_source TEXT NOT NULL DEFAULT 'Reactor';
ALTER TABLE samples ADD COLUMN IF NOT EXISTS product_name TEXT NOT NULL DEFAULT '';
ALTER TABLE samples ADD COLUMN IF NOT EXISTS sample_process TEXT NOT NULL DEFAULT '';
ALTER TABLE samples ADD COLUMN IF NOT EXISTS selected_tests JSONB NOT NULL DEFAULT '{}'::jsonb;
UPDATE samples
   SET sample_source = CASE WHEN area IN ('Column','Flaker') THEN area ELSE 'Reactor' END
 WHERE sample_source IS NULL OR sample_source = '' OR (sample_source='Reactor' AND area IN ('Column','Flaker'));
CREATE INDEX IF NOT EXISTS ix_samples_source_status ON samples (sample_source, status, id DESC);
