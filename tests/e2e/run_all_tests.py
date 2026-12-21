"""Run every CareFlow end-to-end test in one go and keep a dated report.

    python tests/e2e/run_all_tests.py            (headless)
    python tests/e2e/run_all_tests.py --headed   (watch the browser, for a demo)

Any extra arguments are passed to pytest. The JUnit report is saved in
tests/e2e/reports/results-<date>-<time>.xml (for the wiki test summary page).
"""
import sys
from datetime import datetime
from pathlib import Path

import pytest

E2E_DIR = Path(__file__).resolve().parent


def main() -> int:
    started = datetime.now()
    reports = E2E_DIR / "reports"
    reports.mkdir(exist_ok=True)
    report = reports / f"results-{started:%Y-%m-%d-%H%M%S}.xml"

    print(f"CareFlow E2E run {started:%d/%m/%Y %H:%M:%S}")
    exit_code = pytest.main(
        [str(E2E_DIR), "-c", str(E2E_DIR / "pytest.ini"), f"--junitxml={report}", *sys.argv[1:]]
    )

    result = "ALL PASSED" if exit_code == 0 else f"FAILED (pytest exit code {int(exit_code)})"
    print(f"CareFlow E2E run {started:%d/%m/%Y %H:%M:%S}: {result}")
    print(f"Report: {report}")
    return int(exit_code)


if __name__ == "__main__":
    sys.exit(main())
