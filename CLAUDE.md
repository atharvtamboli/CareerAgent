# CareerAgent: working notes for agents

## Layout
- `api/` FastAPI hosted service (`uvicorn api.main:app`), `core/` shared domain logic, `worker/` catalogue and alert
  worker (`python -m worker.runner`), `ops/` operator entry points (`ops/pilot.py` is the gunicorn target `ops.pilot:app`,
  `python -m ops.seed`, `python -m ops.job_alert`, `ops/load.py` locust), `migrations/` + `alembic.ini` (PostgreSQL).
- `pilot/` legacy Flask + SQLite pilot and the source, parsing and integration adapters the hosted API also imports.
  Run its entry points from the repository root as modules: `python -m pilot.profile_app`, `python -m pilot.career`,
  `python -m pilot.phase4 --watch`, `python -m pilot.pilot_backup`, `python -m pilot.pilot_metrics`. Templates and
  static files live in `pilot/templates` and `pilot/static` (Flask resolves them from the module directory).
  The pilot is intentionally not ruff-formatted; do not reformat it.
- `frontend/` Next 16 + React 19 + Tailwind 4. Playwright specs in `frontend/e2e/`; `frontend/pages.mjs` builds the
  static GitHub Pages demo (run as `node pages.mjs` from `frontend/`). Keep the pixel-art/explorer visual identity.
- `tests/` pytest only under `tests/bloom`; everything else is unittest discovered by file pattern (`*_checks.py`,
  `postgres_rehearsal.py`, `soak.py`, `browser_server.py`). Do not move or rename test files without updating the
  discovery patterns in `.github/workflows/production.yml` and `release.yml`.
- `docs/` is canonical documentation; `docs/archive/` holds integration-era records. Root keeps only README, LICENSE,
  SECURITY, CONTRIBUTING, CHANGELOG, CLAUDE.md, pyproject.toml (tool config only) and the requirements/Docker files.

## Environment
- Python 3.11 venv at `.venv` (created from `/opt/homebrew/bin/python3.11`; the system python3 is 3.14). Node 22.
- Install: `.venv/bin/pip install -r requirements-test.txt ruff==0.17.7 mypy==2.4.1`; `cd frontend && npm ci`.
- Local PostgreSQL 17 via brew. Throwaway DB: `createdb careeragent_x_$(date +%s)` and
  `export CAREER_TEST_DATABASE_URL=postgresql+asyncpg://$(whoami)@127.0.0.1/<that name>`; `dropdb` it afterwards.
- Docker is not installed locally: the Compose stack and the CI `stack` job cannot be reproduced here.
- Playwright Chromium lives in `~/Library/Caches/ms-playwright`. Check free disk before installing anything.

## Gates (mirror .github/workflows/production.yml and release.yml; run from the repository root)
```sh
.venv/bin/python -m pytest -q tests/bloom
.venv/bin/ruff check . --select E9,F63,F7,F82
.venv/bin/mypy --ignore-missing-imports --follow-imports=skip api/security.py api/extraction.py worker/runner.py ops/seed.py
CAREER_TEST_DATABASE_URL=postgresql+asyncpg://$(whoami)@127.0.0.1/<db> .venv/bin/python -m coverage run \
  --source=core.matching,core.privacy,api.workspace,api.billing -m unittest discover -s tests -p '*.py'
.venv/bin/python -m coverage report -m
for f in core/matching.py core/privacy.py api/workspace.py; do .venv/bin/python -m coverage report --fail-under=80 "$f"; done
.venv/bin/ruff format --check core worker api ops
cd frontend && npm run lint && npm run typecheck && npm run build && npm audit --audit-level=high
```
Browser suite without Docker: start the stand-in stack (`DATABASE_URL` to a throwaway PostgreSQL, `alembic upgrade head`,
`python -m ops.seed` with `CAREER_ENV=development CAREER_FIXTURES=1 CAREER_APPROVED_SOURCES=""`, then
`python tests/browser_server.py` which serves Flask on 15051 and FastAPI on 18001), build Next with
`CAREER_PILOT_ORIGIN=http://127.0.0.1:15051 CAREER_API_ORIGIN=http://127.0.0.1:18001 npm run build`, start it with
`npx next start -p 13001`, then run `TEST_ORIGIN=http://127.0.0.1:13001 npx playwright test` from `frontend/`.
CI uses `PLAYWRIGHT_CHANNEL=chrome`; locally the bundled Chromium is fine. Rebuild `.next` without the test origins before a deploy.

## Conventions
- Absolute imports everywhere (`from pilot.career import ...`, `from core.matching import ...`); no `sys.path` hacks
  except in scripts run by path such as `tests/browser_server.py`.
- Never commit `*.sqlite`, `.env`, tokens or client secrets; `.env.example` lists every variable.
- Commit or push only when the owner asks. Keep `docs/` as the single place for documentation.
