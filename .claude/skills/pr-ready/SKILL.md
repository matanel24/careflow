---
name: pr-ready
description: Get the current branch ready for a pull request to main
disable-model-invocation: true
---

Changed files:
!`git diff main...HEAD --stat`

1. Run `cd backend && pytest -q`. Stop if it fails.
2. If anything in `frontend/` changed, run `cd frontend && npm run build`. Stop if it fails.
3. If a file in `database/migrations/` was added: check it enables RLS on every new table
   and has no `GRANT ... TO anon`. If one is missing, say so.
4. Look for leftovers: `console.log`, `print(` debug lines, commented-out code, keys or
   `.env` values. List them, do not fix them silently.
5. Draft a PR description: what changed, why, how it was tested, `AB#<id>` of the work item.
   Show it to me and wait. Do not open the PR.
