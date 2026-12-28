# CareFlow – Clinic Management System

Software Engineering project 5787 (2026–27).
Team: Matanel Saltsman, Evyatar Refua, Ori Pinto, Noam Ziv Hason.

CareFlow manages a network of clinics: appointments and reception, patient records and prescriptions, pharmacy and inventory, staff and billing, and an AI assistant for the clinic.

## Tech stack
- **Frontend:** React (Vite)
- **Backend:** Python (FastAPI)
- **Database:** Supabase (shared cloud PostgreSQL)
- **Run:** Docker + Docker Compose

## Project structure
```
careflow/
├── frontend/              React (Vite) – all the screens
│   ├── src/
│   └── Dockerfile
├── backend/               Python (FastAPI) – API server
│   ├── main.py            app + CORS + router registration
│   ├── db.py              shared Supabase connection: get_supabase()
│   ├── routers/           one file per feature (e.g. ai_requests.py)
│   ├── requirements.txt
│   └── Dockerfile
├── database/migrations/   SQL files, run in number order in Supabase
├── tests/e2e/             Playwright end-to-end tests + run_all_tests.py
├── docker-compose.yml     runs frontend + backend together
├── .env.example           template – copy to .env
└── .env                   secrets – NOT in Git (each member keeps their own)
```

## Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) – installed and **running**
- [Git](https://git-scm.com/downloads)
- VS Code (or any IDE)
- *(Optional, for running without Docker or running E2E tests)* Python 3.11+ and Node.js 20+

## How to run
1. Clone the repository (first time only):
   ```bash
   git clone https://github.com/matanel24/careflow.git
   cd careflow
   ```
   Already cloned? Get the latest code:
   ```bash
   git checkout main
   git pull
   ```
2. Create your `.env` file from the template, and fill in the Supabase values (get them privately from the team – **never commit secrets or `.env` to Git**):
   ```bash
   cp .env.example .env
   ```
   (Windows PowerShell: `copy .env.example .env`)
   Without `.env` the app still starts, but database requests return `503 Database is not configured`.
   `SUPABASE_KEY` must be the **service_role** key, not the anon key: Row-Level Security is on for every table (migration 010), so only the backend can read the data.
3. Build and start the full system:
   ```bash
   docker compose up -d --build
   ```
   The first build takes a few minutes. It is ready when both containers are up and healthy (`docker compose ps`).
4. Service URLs & ports:
   - **Frontend:** http://localhost:5173 – CareFlow web application (shows server status `מחובר (ok)`)
   - **Backend API:** http://localhost:8000 (health check: http://localhost:8000/health)
   - **Swagger / OpenAPI docs:** http://localhost:8000/docs

5. First time on a new database only: run the SQL files in `database/migrations/` in number order (`001`, `002`, ... `012`) in Supabase -> SQL Editor.

To stop: `docker compose down`.
To inspect logs: `docker compose logs -f`.
After changing `requirements.txt` or `package.json`, rebuild: `docker compose up -d --build -V`.

## Deploying to a server (production)
Production uses a separate file, `compose.prod.yaml`: the React app is built and served by Caddy (ports 80/443, automatic HTTPS), and the API is reached under `/api`. Step by step (Azure VM, `.env`, HTTPS, update, rollback): [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
```bash
docker compose -f compose.prod.yaml up -d --build
```

## API endpoints
Full live list with "try it": http://localhost:8000/docs

| Method | Path | Description | Owner |
|---|---|---|---|
| GET | `/health` | Server status | Noam |
| POST | `/ai-requests` | Ask the clinic AI assistant; every request is logged | Matanel |
| GET | `/ai-requests` | Latest AI log rows (newest first) | Matanel |
| POST | `/ai/symptom-check` | Check symptoms (red-flag alert + specialist recommendation) | Matanel |
| GET | `/appointments` | List appointments sorted by appointment_time | Ori |
| GET | `/appointments/schedule` | Doctor's daily schedule & available slots | Ori |
| GET | `/appointments/next-free` | Next available slots for a specialty/doctor | Matanel |
| POST | `/appointments` | Book a new appointment (blocks double-booking, 409 if taken) | Ori |
| PATCH | `/appointments/{id}/check-in` | Check in a patient at reception | Ori |
| PATCH | `/appointments/{id}/cancel` | Cancel an appointment and free its slot | Ori |
| GET/POST/DELETE | `/appointments/blocked-slots` | View, add (`/block-slot`), or remove blocked doctor slots | Ori |
| GET/POST | `/patients` | List patients or add a new patient | Noam |
| GET | `/patients/{id}/history` | Patient medical history (allergies, chronic conditions, diagnoses, visit summaries) | Noam |
| GET/POST | `/visit-summaries` | List or save clinical visit summaries (User Story #72) | Noam |
| POST | `/prescriptions` | Issue a new digital prescription (status `Active`) | Noam |
| GET | `/medications` | List medication inventory sorted by name (low stock shown in red) | Evyatar |
| GET | `/medications/low-stock` | List medications below minimum stock level | Evyatar |
| POST | `/medications/{id}/receive` | Receive a medication shipment and update stock/batch/expiry | Evyatar |
| GET | `/pharmacy/prescriptions` | List patient prescriptions for pharmacy dispensing | Evyatar |
| POST | `/pharmacy/prescriptions/{id}/dispense` | Dispense a prescription (blocks expired or out-of-stock meds) | Evyatar |
## Adding a new endpoint
1. Create `backend/routers/<feature>.py` with an `APIRouter`.
2. Use `get_supabase()` from `db.py` to read/write the database.
3. In `main.py` add `from routers import <feature>` and `app.include_router(<feature>.router)`.
4. Add a row to the API endpoints table above.
5. A new table in a migration: add `ALTER TABLE public.<table> ENABLE ROW LEVEL SECURITY;` and do **not** grant it to `anon`.

## Clinic AI assistant (story #106)
The "שאל את העוזר" screen is a chat. The backend sends the question (identifiers masked) to
Google Gemini together with the approved clinic information in `backend/knowledge/clinic_info.md`,
and the model answers **only** from that file. If the answer is not there, the user gets
"לא בטוח, אעביר לנציג אנושי" and a "העבר לנציג" button.

To turn on real answers you need a free Gemini API key:
1. Go to https://aistudio.google.com and sign in with a Google account.
2. Click **Get API key** → **Create API key**.
3. Put it in your own `.env` (never in Git or in chat): `GEMINI_API_KEY=...`
4. Optional: `AI_MODEL=` another model name (default `gemini-flash-lite-latest`).
5. Restart: `docker compose up --build`

Without a key the screen still works and shows a friendly "העוזר אינו זמין" message (logged as `error`).
To change what the assistant knows, edit `clinic_info.md` only.

**Fallback (story #162):** if the model does not answer within **10 seconds**, or the call fails,
the API still returns a normal response with a clear Hebrew message (`status` = `timeout` / `error`),
the screen shows a warning banner, the question stays in the text box so it can be sent again,
and the failure is saved in the AI log.

## AI request log (story #157)
Every call to the AI assistant saves one row in `ai_requests`: `user_name`, `feature`, `created_at`,
`question`, `answer`, `status` (`ok` / `unsure` / `timeout` / `error`), `error`, `model` and `response_ms`.
- Patient identifiers (ID numbers, phone numbers, emails) are replaced with `***` by
  `backend/ai/masking.py`, **before** the text is sent to the model and before it is saved.
- **Retention:** AI logs are kept for at least 12 months. There is no automatic delete job;
  do not delete rows younger than 12 months.
- DB change: `database/migrations/001_ai_logging.sql` (run once in Supabase → SQL Editor).

## Tests
There are two kinds of tests. Run both before a release.

| Kind | What it checks | Where | Needs the site running? |
|---|---|---|---|
| Unit / API (`pytest`) | Backend logic with a fake database (`FakeSupabase`), never the real one | `backend/tests/` | No |
| End-to-end (Playwright) | The real site in a browser (`test_smoke` + `TC01`–`TC10`), against Supabase | `tests/e2e/` | Yes |

### 1. Backend unit & integration tests (`pytest`)
Tests live in `backend/tests/` (`pytest` + FastAPI `TestClient`). Latest verified result: **`141 passed`**.

Run with Docker:
```bash
docker compose run --rm backend pytest
```
Or locally from the virtual environment:
```bash
pytest
```

### 2. Frontend E2E system tests (Playwright)
One time per computer (Python 3.10+ required):
```bash
pip install -r tests/e2e/requirements.txt
python -m playwright install chromium
```
Every time: start the site, then run all 11 tests (`test_smoke` + `TC01`–`TC10`) with one command:
```bash
docker compose up -d --build
python tests/e2e/run_all_tests.py
```
The program prints the date and time and saves a JUnit report in `tests/e2e/reports/`.
Watch the browser: `python tests/e2e/run_all_tests.py --headed --slowmo 500`.
One test only: `python -m pytest tests/e2e/test_tc01_red_flag.py -c tests/e2e/pytest.ini`.

The E2E tests need `.env` with the real Supabase `service_role` key, and TC03 (AI assistant) also needs a working `GEMINI_API_KEY`. They create data whose names start with `E2E-`; delete it with `delete from appointments where patient_name like 'E2E-%';` (and the same for patients). More in [tests/e2e/README.md](tests/e2e/README.md).

The Azure DevOps Test Cases (`TC01`–`TC10`) are linked to the user stories; the query `testCasesWithStories` shows them together.

## Git workflow (PR policy)
- Nobody pushes directly to `main`.
- Each member works in their own branch: `feature/<name>-<short-description>` (e.g. `feature/ori-list-appointments`).
- When done, open a Pull Request to `main`.
- At least **1 approval** is required before merge. The team leader (Matanel) approves PRs; Matanel's own PRs are approved by another member.
- Pull `main` before starting new work: `git checkout main && git pull`.

## Project management
Backlog, sprints and wiki are in Azure DevOps (project "Care Flow").
