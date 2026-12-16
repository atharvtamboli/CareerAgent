# CareerAgent

CareerAgent is a portfolio project that brings public employer openings into one searchable catalogue alongside a local résumé and application workspace.

![CareerAgent pixel demo landing page, labelled synthetic](docs/demo-start.jpg)

[Open the interactive demo](https://atharvtamboli.github.io/CareerAgent/). Demo profiles and matched jobs are synthetic. [See a screenshot of the sample matches](docs/demo-matches.jpg).

## What it does

- Reviews public applicant tracking system (ATS) boards, ingests permitted listings, and keeps the original employer links and source status.
- Normalizes locations, groups likely duplicate listings, and lets users search the shared catalogue by role, company and location.
- Supports local résumé review and an application workspace. The legacy Flask pilot has its own account and storage.

## Architecture

```mermaid
flowchart LR
    ATS["Public ATS feeds"] --> Worker["Python worker"]
    Worker --> Catalog["PostgreSQL"]
    Web["Next.js workspace"] --> API["FastAPI"]
    API --> Catalog
    Web --> Pilot["Flask pilot"]
    Pilot --> Local["SQLite"]
    Demo["GitHub Pages demo"] --> Fixtures["Synthetic profiles and matches"]
```

## Tech stack

Next.js, React, TypeScript, FastAPI, Flask, Python, PostgreSQL, Alembic, SQLite and Docker Compose. GitHub Actions runs the checks. GitHub Pages serves the isolated static demo.

## Run locally

With Docker Compose v2, run this from the repository root to start Next.js, FastAPI, Flask, the worker and PostgreSQL.

```sh
docker compose up --build -d
```

Open [Next.js](http://127.0.0.1:3100), [FastAPI readiness](http://127.0.0.1:8000/readyz) or [the Flask pilot](http://127.0.0.1:5050). The local catalogue starts empty unless seeded or populated. See the single [.env.example](.env.example) for optional settings and [architecture](docs/ARCHITECTURE.md) for an isolated run.

## Tests and CI

[![Production checks](https://github.com/atharvtamboli/CareerAgent/actions/workflows/production.yml/badge.svg?branch=main)](https://github.com/atharvtamboli/CareerAgent/actions/workflows/production.yml) [![Release checks](https://github.com/atharvtamboli/CareerAgent/actions/workflows/release.yml/badge.svg?branch=main)](https://github.com/atharvtamboli/CareerAgent/actions/workflows/release.yml)

CI defines Python integration and security checks, PostgreSQL migration rehearsal, a Compose and browser smoke test, a frontend build and dependency and credential scans. For a focused local regression check, use `python -m pytest -q tests/bloom tests/security_checks.py` after installing [test requirements](requirements-test.txt). See the [handoff](docs/HANDOFF.md) for recorded results.

## What I built and learned

- Connected board review, ingestion, deduplication and search while preserving original posting links and name verification status.
- Integrated the JobBloom pixel frontend with the CareerAgent workspace and kept the static walkthrough separate from private services.
- Built audit and review tools for source coverage, link integrity, relevant results and duplicate candidates. Fetch success, organization identity and search accuracy each need their own evidence.

## Limitations

- **India coverage is thin.** The recorded local snapshot had 497 India-labelled source listings out of 24,077 (2.06%). Coverage is skewed toward overseas public ATS listings, and a missing India label does not establish a foreign location or user eligibility.
- **Source exclusions.** CareerAgent has no permitted feeds for Internshala, Naukri, LinkedIn or Wellfound and does not scrape them.
- **Employer identity.** The snapshot marked 298 of 391 approved boards (76.21%) as having unverified employer names. The UI labels those boards.
- **Accuracy.** Independent precision and recall remain unmeasured pending owner labels. Synthetic and self-made regression data exercise known cases and do not establish accuracy.
- **Link integrity.** In a recorded 200-link sample, 136 returned a direct 2xx and 64 returned 301, 302, 303, 307 or 308. The check counted redirects separately and did not follow the targets. It recorded zero 404/410 and zero inconclusive results. The sample does not establish current vacancy status.
- **Hosting and private data.** The full app is not production-hosted. The Flask pilot stores private data on SQLite. Hosted private flows, Google/Gmail login and OCR are unverified.
- **Status and licence.** This is a frozen portfolio project, not a commercial product. The source is available for review, not licensed for redistribution. The project licence and written JobBloom permission are pending.

[Architecture](docs/ARCHITECTURE.md) · [Limitations](docs/LIMITATIONS.md) · [Source policy](docs/SOURCE_POLICY.md) · [Open discovery and evaluation](docs/OPEN_DISCOVERY.md) · [Feature parity](docs/FEATURE_PARITY.md) · [Handoff](docs/HANDOFF.md) · [Third-party notices](NOTICE/THIRD_PARTY.md)

[Portfolio summary](docs/PORTFOLIO_SUMMARY.md)
