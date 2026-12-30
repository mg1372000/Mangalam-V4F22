-- SECTION: Equipment and material master extension
-- Additive only: retain all existing master list rows and historical references.
ALTER TABLE master_items ADD COLUMN IF NOT EXISTS density NUMERIC;
ALTER TABLE master_items ADD COLUMN IF NOT EXISTS equipment_id TEXT;
ALTER TABLE master_items ADD COLUMN IF NOT EXISTS equipment_type TEXT;
ALTER TABLE master_items ADD COLUMN IF NOT EXISTS moc TEXT;
ALTER TABLE master_items ADD COLUMN IF NOT EXISTS material_name TEXT;
ALTER TABLE master_items ADD COLUMN IF NOT EXISTS capacity_l NUMERIC;
ALTER TABLE master_items ADD COLUMN IF NOT EXISTS last_calibration_date DATE;
ALTER TABLE master_items ADD COLUMN IF NOT EXISTS next_calibration_due DATE;

CREATE UNIQUE INDEX IF NOT EXISTS ux_master_equipment_id
  ON master_items (equipment_id)
  WHERE kind='equip' AND equipment_id IS NOT NULL AND equipment_id <> '';

CREATE INDEX IF NOT EXISTS ix_master_equipment_material
  ON master_items (material_name)
  WHERE kind='equip';
