-- Story #25 "Block expired medications" (Task 273)
-- Run this file ONCE in the Supabase SQL editor. Do NOT edit schema.sql.
--
-- Same function as in 005_dispensing.sql, plus ONE more check inside the same transaction:
-- a medication whose expiry_date has passed cannot be dispensed.
-- "Passed" = before today in Israel time, so a medication that expires TODAY can still be dispensed.
-- The error text is 'MEDICATION_EXPIRED <date>'; the backend turns it into HTTP 400 with a Hebrew message.

CREATE OR REPLACE FUNCTION dispense_prescription(p_prescription_id bigint, p_pharmacist text)
RETURNS jsonb
LANGUAGE plpgsql
AS $$
DECLARE
  v_rx prescriptions%ROWTYPE;
  v_stock int;
  v_expiry date;
BEGIN
  -- FOR UPDATE locks the row, so two pharmacists cannot dispense it at the same moment
  SELECT * INTO v_rx FROM prescriptions WHERE id = p_prescription_id FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'PRESCRIPTION_NOT_FOUND';
  END IF;
  IF v_rx.status = 'Dispensed' THEN
    RAISE EXCEPTION 'ALREADY_DISPENSED';
  END IF;
  IF v_rx.expiration_date < current_date THEN
    RAISE EXCEPTION 'PRESCRIPTION_EXPIRED';
  END IF;

  SELECT stock_quantity, expiry_date INTO v_stock, v_expiry
    FROM medications WHERE id = v_rx.medication_id FOR UPDATE;

  -- NEW in Story #25: never dispense an expired medication
  IF v_expiry IS NOT NULL AND v_expiry < (now() AT TIME ZONE 'Asia/Jerusalem')::date THEN
    RAISE EXCEPTION 'MEDICATION_EXPIRED %', v_expiry;
  END IF;

  IF coalesce(v_stock, 0) < v_rx.quantity THEN
    RAISE EXCEPTION 'NOT_ENOUGH_STOCK';
  END IF;

  UPDATE prescriptions
     SET status = 'Dispensed', dispensed_at = now(), dispensed_by = p_pharmacist
   WHERE id = p_prescription_id;

  UPDATE medications
     SET stock_quantity = stock_quantity - v_rx.quantity
   WHERE id = v_rx.medication_id
  RETURNING stock_quantity INTO v_stock;

  INSERT INTO dispensing_records (prescription_id, medication_id, quantity, pharmacist_name)
  VALUES (p_prescription_id, v_rx.medication_id, v_rx.quantity, p_pharmacist);

  RETURN jsonb_build_object(
    'prescription_id', p_prescription_id,
    'medication_id', v_rx.medication_id,
    'quantity', v_rx.quantity,
    'stock_quantity', v_stock
  );
END;
$$;

-- Security (migration 010): only the backend (service_role) may run the function, not anon
REVOKE EXECUTE ON FUNCTION public.dispense_prescription(bigint, text) FROM anon, authenticated, public;
GRANT EXECUTE ON FUNCTION public.dispense_prescription(bigint, text) TO service_role;

-- Demo data: no change needed. 'נורופן' already has expiry_date 2026-10-31 (migration 004),
-- so it is the expired medication in the demo.
