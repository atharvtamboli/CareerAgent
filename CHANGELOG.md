# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased
### Changed
- Repository layout: the legacy Flask pilot modules, `templates/` and `static/` now live in the `pilot/` package and
  run as `python -m pilot.<module>`; `scripts/job_alert.py` became `ops/job_alert.py`; Playwright specs moved to
  `frontend/e2e/`; integration-era documents moved to `docs/archive/`.
- Added `pyproject.toml` (ruff, mypy, pytest and coverage configuration mirroring CI), `CLAUDE.md` and `CONTRIBUTING.md`.
