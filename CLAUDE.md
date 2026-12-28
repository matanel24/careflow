# CareFlow

Clinic system: React (Vite) in `frontend/`, FastAPI in `backend/`, Supabase (Postgres) as the database.

## Check your work
- Backend tests: `cd backend && pytest -q` (141 tests, fake DB, no network). Run after every backend change.
- Frontend build: `cd frontend && npm run build`.
- E2E (needs `docker compose up -d --build` and a real `.env`): `python tests/e2e/run_all_tests.py`.
  One test: `python -m pytest tests/e2e/test_tc01_red_flag.py -c tests/e2e/pytest.ini`.

## Database rules
- Never edit a file in `database/migrations/` that already exists. Add the next number instead (a hook enforces this).
- Every new table: `ALTER TABLE ... ENABLE ROW LEVEL SECURITY;` and no `GRANT ... TO anon`. See `010_enable_rls.sql`.
- The backend uses the `service_role` key. It must never reach `frontend/` or any `VITE_` variable.

## Conventions
- Times are Israel time. Never hard-code `+02`: summer time is `+03` (see the TC07 bug, PR #37).
- E2E test data starts with `E2E-` and uses dates in 2027, so cleanup can find it.
- One branch per task (`feature/<name>-<topic>`), PR to `main`, one teammate approves. Put `AB#<work item>` in the PR title.
- Deployment: `docs/DEPLOYMENT.md`. Render has no auto-deploy: after a merge, run Manual Deploy.
