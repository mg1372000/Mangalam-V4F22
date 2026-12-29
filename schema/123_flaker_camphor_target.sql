-- SECTION: Flaker QC target by grade
-- Additive only; existing grade component JSON is retained for historical reference.
ALTER TABLE flaker_grades ADD COLUMN IF NOT EXISTS camphor_purity_target NUMERIC;
