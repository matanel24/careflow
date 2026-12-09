-- Security fix (Supabase advisor, 06/12/2026: "rls_disabled_in_public", "sensitive_columns_exposed").
-- Until now every table was readable and writable by anyone with the project URL and the public
-- (anon) key. After this file only the backend can reach the data: it connects with the
-- service_role key (kept in .env only), which bypasses Row-Level Security.
--
-- Run once in the Supabase SQL Editor. BEFORE running it, every team member must put the
-- service_role key in SUPABASE_KEY in .env (Project Settings -> API keys), or the app stops working.

-- 1. Turn on RLS for every table in the public schema. No policies are created, so the anon and
--    authenticated roles get no rows at all.
DO $$
DECLARE
  t record;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.tablename);
  END LOOP;
END $$;

-- 2. Take back the direct rights that earlier migrations gave to the public roles.
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.dispense_prescription(bigint, text) FROM anon, authenticated, public;

-- 3. Tables created later must not be open by default either.
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM anon, authenticated;

-- Check (should list every table with rowsecurity = true):
-- SELECT tablename, rowsecurity FROM pg_tables WHERE schemaname = 'public';
