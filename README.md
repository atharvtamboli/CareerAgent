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

## Project wrap-up

We wrapped up active development on 17 December 2026. CareerAgent began with a problem we faced as students. Internships were scattered across employer sites, placement notices and email, and a promising listing could still be a poor fit for our graduation year, location or experience. We wanted one place to find openings, understand the requirements and prepare an application we could stand behind.

### What we built

1. **A local student pilot.** We started with Flask and SQLite, collecting public employer postings and pairing them with a resume profile the student could correct and confirm. We added eligibility explanations, keyword and optional MiniLM matching, saved jobs, deadline alerts, private campus and email imports, reviewed DOCX application drafts, a tracker and calendar export.
2. **The JobBloom integration.** We brought JobBloom's pixel journey into a Next.js workspace and connected resume review, eligibility, bookmarks, skill inventory and learning plans to the application flow. We added FastAPI, PostgreSQL migrations and a background worker, rehearsed the stack locally with Docker Compose, and published a static walkthrough on GitHub Pages.
3. **Discovery without a paid search API.** We expanded beyond the initial employer feeds using an open board registry, Common Crawl for candidate discovery and public ATS endpoints for validation. We added board approval, source health and refresh checks, vacancy grouping, and employer and location filters that preserve posting provenance.
4. **A measurable handoff.** The final local snapshot recorded **391 approved boards and 24,077 active listing rows**, including **497 India-labelled** and **9,157 remote-labelled** rows. A vacancy can appear on multiple boards. We left review sheets for live search relevance and duplicate grouping, along with the results of a 200-link sample. See the [discovery and evaluation notes](docs/OPEN_DISCOVERY.md) and [engineering handoff](docs/HANDOFF.md).

### What we learned

- **Coverage comes before ranking.** A larger catalogue helps only when it includes the internships students are actually looking for. Geography, freshness, employer identity and duplicate listings all affect how useful that catalogue is.
- **Students need to see why a role fits.** Published requirements and confirmed resume details make recommendations easier to inspect. Missing information belongs in the review queue, where the student can make the call.
- **Discovery and verification are separate jobs.** A crawl can surface a board slug, while a live source check and employer evidence determine how confidently we can present it. An HTTP response also says little about whether a vacancy is still accepting applications.
- **Regression tests and live evaluation answer different questions.** Controlled fixtures helped us catch breakage. Precision for live search and duplicate grouping still needed human labels, and operating a hosted student service still needed validation. The GitHub Pages walkthrough and the local full stack are the deliverables we leave behind.

Thanks to everyone who built, reviewed and tested CareerAgent and JobBloom with us.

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
