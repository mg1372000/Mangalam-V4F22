-- Batch number correction: keep every FK-linked record attached when the primary key changes.
-- The API updates non-FK references (samples, BMR data, alerts, material transactions and request IDs)
-- in the same transaction. Historical audit and sample-history snapshots are deliberately immutable.
ALTER TABLE temperature_readings DROP CONSTRAINT IF EXISTS temperature_readings_batch_no_fkey;
ALTER TABLE temperature_readings ADD CONSTRAINT temperature_readings_batch_no_fkey
  FOREIGN KEY (batch_no) REFERENCES batches(batch_no) ON UPDATE CASCADE;
ALTER TABLE batch_consumption DROP CONSTRAINT IF EXISTS batch_consumption_batch_no_fkey;
ALTER TABLE batch_consumption ADD CONSTRAINT batch_consumption_batch_no_fkey
  FOREIGN KEY (batch_no) REFERENCES batches(batch_no) ON UPDATE CASCADE;
ALTER TABLE batch_sources DROP CONSTRAINT IF EXISTS batch_sources_batch_no_fkey;
ALTER TABLE batch_sources ADD CONSTRAINT batch_sources_batch_no_fkey
  FOREIGN KEY (batch_no) REFERENCES batches(batch_no) ON UPDATE CASCADE;
ALTER TABLE batch_sources DROP CONSTRAINT IF EXISTS batch_sources_src_batch_fkey;
ALTER TABLE batch_sources ADD CONSTRAINT batch_sources_src_batch_fkey
  FOREIGN KEY (src_batch) REFERENCES batches(batch_no) ON UPDATE CASCADE;
ALTER TABLE qc_results DROP CONSTRAINT IF EXISTS qc_results_batch_no_fkey;
ALTER TABLE qc_results ADD CONSTRAINT qc_results_batch_no_fkey
  FOREIGN KEY (batch_no) REFERENCES batches(batch_no) ON UPDATE CASCADE;
