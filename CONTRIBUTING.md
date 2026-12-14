# Contributing

## Setup
Python 3.11 and Node 22. From the repository root:

~~~sh
python3.11 -m venv .venv && .venv/bin/pip install -r requirements-test.txt ruff==0.17.7 mypy==2.4.1
cd frontend && npm ci
~~~

## Layout
`api/`, `core/`, `worker/`, `ops/` and `migrations/` form the hosted PostgreSQL stack. `pilot/` is the legacy Flask/SQLite
pilot and the adapters shared with the API; run its entry points as modules (`python -m pilot.profile_app`). `frontend/`
is the Next.js app with Playwright specs in `frontend/e2e/`. `tests/` holds pytest (`tests/bloom`) and unittest files.
Documentation lives in `docs/`; see [CLAUDE.md](CLAUDE.md) for the full map and environment notes.

## Before opening a pull request
Run the gates in [CLAUDE.md](CLAUDE.md) (they mirror `.github/workflows/production.yml` and `release.yml`): pytest,
`ruff check . --select E9,F63,F7,F82`, mypy on the four typed files, the unittest suite with coverage against a
disposable PostgreSQL database, `ruff format --check core worker api ops`, and the frontend lint, typecheck, build and
Playwright suite. Do not reformat `pilot/`, `tests/` or `migrations/`.

Keep commits small and focused, update `docs/` with behaviour changes, and never commit SQLite stores, `.env` files or
credentials. Report credential exposure through [SECURITY.md](SECURITY.md); deployment steps are in
[docs/OPERATIONS.md](docs/OPERATIONS.md).
