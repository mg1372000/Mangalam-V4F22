-- SECTION: Stage E1 (e-BMR / QC / admin options)    FILE VERSION: 1.0
-- Safe to run on every start. Nothing is dropped.
SET TIME ZONE 'Asia/Kolkata';
ALTER TABLE samples ADD COLUMN IF NOT EXISTS spec_info BOOLEAN NOT NULL DEFAULT FALSE;  -- in-process sample: limits are a guide only, no pass/fail
ALTER TABLE samples ADD COLUMN IF NOT EXISTS purpose   TEXT    NOT NULL DEFAULT '';     -- feed | inprocess | final | ''
ALTER TABLE samples ADD COLUMN IF NOT EXISTS extra     JSONB   NOT NULL DEFAULT '{}';   -- extra tests such as SAT %
