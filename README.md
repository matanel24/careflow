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
├── frontend/              React (Vite) – start screen
│   ├── src/
│   └── Dockerfile
├── backend/               Python (FastAPI) – API server
│   ├── main.py            app + CORS + router registration
│   ├── db.py              shared Supabase connection: get_supabase()
│   ├── routers/           one file per feature (e.g. ai_requests.py)
│   ├── requirements.txt
│   └── Dockerfile
├── docker-compose.yml     runs frontend + backend together
├── .env.example           template – copy to .env
└── .env                   secrets – NOT in Git (each member keeps their own)
```

## Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) – installed and **running**
- [Git](https://git-scm.com/downloads)
- VS Code (or any IDE)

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
2. Create your `.env` file from the template, and fill in the Supabase values (get them privately from the team – never commit them):
   ```bash
   cp .env.example .env
   ```
   (Windows PowerShell: `copy .env.example .env`)
   Without `.env` the app still starts, but database requests return `503 Database is not configured`.
   `SUPABASE_KEY` must be the **service_role** key, not the anon key: Row-Level Security is on for every table (migration 010), so only the backend can read the data.
3. Build and start everything:
   ```bash
   docker compose up --build
   ```
   The first build takes a few minutes. It is ready when you see `VITE ... ready` and `Application startup complete`.
4. Open:
   - Frontend: http://localhost:5173 – shows "CareFlow" and the server status `{"status":"ok"}`
   - Backend health check: http://localhost:8000/health
   - API docs (all endpoints, try them live): http://localhost:8000/docs

To stop: `Ctrl+C`, then `docker compose down`.
After changing `requirements.txt` or `package.json`, rebuild: `docker compose up --build -V`.

## API endpoints
| Method | Path | Description | Owner |
|---|---|---|---|
| GET | `/health` | Server status | Noam |
| POST | `/ai-requests` | Ask the clinic AI assistant; every request is logged | Matanel |
| GET | `/ai-requests` | Latest AI log rows (newest first) | Matanel |
| GET | `/appointments` | List appointments sorted by appointment_time | Ori |
| GET | `/medications` | List medication inventory sorted by name (low stock shown in red) | Evyatar |
| GET | `/patients/{id}/history` | Patient medical history (allergies, chronic conditions, diagnoses) | Noam |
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
Tests live in `backend/tests/` (pytest + FastAPI TestClient). They never touch the real database:
use the `FakeSupabase` helper from `backend/tests/conftest.py` with `monkeypatch` (example at the top of that file).
```bash
docker compose run --rm backend pytest
```

### End-to-end (system) tests
Phase E tests live in `tests/e2e/` (Python + Playwright). They open the real running site, so start it with `docker compose up -d --build`, then run `python tests/e2e/run_all_tests.py`. Setup and rules: [tests/e2e/README.md](tests/e2e/README.md).

## Git workflow (PR policy)
- Nobody pushes directly to `main`.
- Each member works in their own branch: `feature/<name>-<short-description>` (e.g. `feature/ori-list-appointments`).
- When done, open a Pull Request to `main`.
- At least **1 approval** is required before merge. The team leader (Matanel) approves PRs; Matanel's own PRs are approved by another member.
- Pull `main` before starting new work: `git checkout main && git pull`.

## Project management
Backlog, sprints and wiki are in Azure DevOps (project "Care Flow").
