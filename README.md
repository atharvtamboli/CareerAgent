# CareerAgent

Find internships and graduate roles, check the evidence behind each match, and prepare applications you review and submit yourself.

[Production plan](docs/PRODUCTION_PLAN.md) · [API contract](docs/openapi.json) · [Operations](docs/OPERATIONS.md) · [Security](SECURITY.md)

## Try the synthetic demo

Install Docker with Compose v2 and run these commands from a clean checkout.

```sh
git clone https://github.com/atharvtamboli/CareerAgent.git
cd CareerAgent
docker compose up --build -d
docker compose ps -a
```

Open [Explore](http://127.0.0.1:3000). Create a throwaway account, open My profile, enter a name, Python, Software Engineer Intern and graduation year 2028. Confirm the profile and open Matches. Demo listings link to example.org. They are synthetic and accept no applications. No provider keys are required.

For the new end-to-end PostgreSQL experience, open [New workspace](http://127.0.0.1:3000/studio/account). Register separately in this store, confirm a résumé and select a match. Prepare a draft, review it, save a version, then download the DOCX. The More menu contains saved roles, alerts, inbox, history, privacy and optional practice export. Account deletion applies to the current store only.

Check [API readiness](http://127.0.0.1:8000/readyz) and [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). Stop with `docker compose down`. Volumes persist.

## How it works

| Component | Responsibility |
| --- | --- |
| frontend/ | Next.js search, matches, tracker, agenda and practice. Same-origin rewrites retain Flask workflows. proxy.ts sets a nonce-based CSP and security headers on Next pages. |

| api/ | FastAPI public catalogue and separate PostgreSQL student API, sessions, profile review, evidence, drafts, export, privacy and sandbox billing. |
| core/ | Deterministic eligibility, ranking, résumé suggestions and pilot privacy. Import from core directly; the root shims were removed. |

| worker/ | PostgreSQL source leases, retries, expiry and deduplicated match and saved-role deadline notifications. Fetches are disabled until approved. |
| migrations/ | Alembic catalogue, private records, operations and sandbox orders. |
| profile_app.py and templates/ | Reference Flask experience, including Google and selected Gmail workflows. |
| ops/ and tests/ | Synthetic seed, load test, PostgreSQL rehearsal, labelled evaluation, browser server and isolation tests. |

**Migration boundary.** The public Next catalogue uses FastAPI. The original private pages and HTML forms use the Flask pilot and SQLite. Routes under /studio use Next.js and the PostgreSQL API through the /rest proxy with a separate cookie. The two stores do not synchronize. Never split a real student's activity across both. Keep production enrollment closed until the [parity checklist](docs/PRODUCTION_PLAN.md) passes.

## Develop and test

Python 3.11 and Node 22 are the CI targets. Create a virtual environment, activate it and install the test dependencies.

```sh
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# Linux or macOS instead use source .venv/bin/activate
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -p "*.py"
```

Set CAREER_TEST_DATABASE_URL to a fresh empty, disposable postgresql+asyncpg database for each integration run. The suite refuses a populated rehearsal target. Set CAREER_TESSDATA and install Poppler plus requirements-ocr.txt for the image-only check. Without these settings the corresponding tests skip. See [operations](docs/OPERATIONS.md) for the environment matrix and restoration drill.

For the standalone reference pilot run `python profile_app.py` and open http://127.0.0.1:5050. For a separate API set DATABASE_URL, run `alembic upgrade head`, then `python -m uvicorn api.main:app --no-access-log`. Start `python -m worker.runner` in a separate process. Use development databases only.

With Compose running, set TEST_ORIGIN to http://127.0.0.1:3000 in your shell and run the web checks.

```sh
cd frontend
npm ci
npx eslint app lib next.config.mjs
npm run build
npx tsc --noEmit
npx playwright install chromium
npx playwright test
```

## What the measurements mean

Synthetic tests exercise known eligibility conflicts and structured document templates. They do not estimate the probability of employment. The short local load run and accelerated worker simulation do not establish hosted capacity. Check the [release ledger](docs/PRODUCTION_PLAN.md) for counts and caveats.

## Release limits

External search, optional embeddings, local generation, Gmail and payments require separate setup. No models, CVs, keys, databases or inbox contents ship with this repository. Real provider verification, final parity acceptance, manual accessibility review, a supervised student pilot and owner approval remain outstanding. Sandbox billing gates only a separate practice export. No live checkout is enabled.

[Privacy draft](docs/PRIVACY.md) · [Terms draft](docs/TERMS.md) · [License notice](LICENSE)
