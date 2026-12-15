# CareFlow end-to-end (system) tests

Phase E, weeks 11-12. Every test here opens the **real running site** in a browser
(Playwright) and checks one Azure DevOps Test Case from start to end, against the real
Supabase database. Unit tests with fake data stay in `backend/tests/`.

## Run (Windows PowerShell, from the repo folder)

Once per computer:

```
pip install -r tests/e2e/requirements.txt
```

```
python -m playwright install chromium
```

Every time:

```
docker compose up -d --build
```

```
python tests/e2e/run_all_tests.py
```

Watch the browser (for the demo):

```
python tests/e2e/run_all_tests.py --headed --slowmo 500
```

One test only:

```
python -m pytest tests/e2e/test_smoke.py -c tests/e2e/pytest.ini
```

`run_all_tests.py` prints the run date and result and saves a report in
`tests/e2e/reports/` (not committed; screenshot the result for the wiki).

## Rules for a new test

| Rule | Example |
|---|---|
| One file per Test Case, named `test_tcNN_<short_name>.py` | `test_tc07_double_booking.py` |
| The module docstring names the Azure DevOps Test Case and the stories | `"""Azure DevOps Test Case TC07 (#<id>), stories #48 #47"""` |
| The test follows the Test Case steps in order and asserts every Expected Result | |
| Every name the test creates starts with the `unique` fixture | `f"{unique} patient"` → `E2E-1734300000123 patient` |
| Appointments use dates in 2027, so they never clash with real ones | |
| Find elements by what the user sees: `get_by_role`, `get_by_label`, `get_by_text` with the exact Hebrew text from the `.jsx` file. If there is nothing stable, add `data-testid` in the component in the same PR | `page.get_by_role("button", name="בית מרקחת")` |
| Prepare data through the API when the step is not what the test checks (`api_url` fixture + `requests`) | |

## Fixtures (`conftest.py`)

- `page`: a fresh browser tab; `page.goto("/")` opens the site.
- `base_url`: frontend, default `http://localhost:5173` (env `E2E_BASE_URL`).
- `api_url`: backend, default `http://localhost:8000` (env `E2E_API_URL`).
- `unique`: a new `E2E-<timestamp>` prefix for each test.
- If the backend is not running, the run stops with one clear message.
