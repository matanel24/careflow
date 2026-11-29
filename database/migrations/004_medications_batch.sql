-- Story #22 "View medication stock" (Task 255)
-- Adds batch number and expiry date to the medication inventory.
-- Do NOT edit schema.sql; run this file once in the Supabase SQL editor.

ALTER TABLE medications
  ADD COLUMN IF NOT EXISTS batch_number TEXT,
  ADD COLUMN IF NOT EXISTS expiry_date DATE;

-- Fictitious sample values for the existing sample rows
UPDATE medications SET batch_number = 'B-1001', expiry_date = '2027-06-30' WHERE name = 'אקמול';
UPDATE medications SET batch_number = 'B-1002', expiry_date = '2027-01-31' WHERE name = 'אופטלגין';
UPDATE medications SET batch_number = 'B-1003', expiry_date = '2026-12-15' WHERE name = 'מוקסיפן';
UPDATE medications SET batch_number = 'B-1004', expiry_date = '2026-10-31' WHERE name = 'נורופן';
