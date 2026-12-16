# Feature inventory and parity gates

A = JobBloom d893b5c. B = CareerAgent 456f391. Status describes the integrated app. File paths include original source locations. Paths are relative to the respective checkout.

## Open discovery, local verification on 17 December 2026

The shared PostgreSQL catalogue contained 24,077 active source rows on 391 boards.
FastAPI and the pixel workspace show original links, source health and unverified name labels.
The pilot retains its own private flows. Greenhouse, Ashby, Lever and SmartRecruiters had
approved boards. Workable returned one posting in a live adapter probe but has no approved
board in this snapshot. All 12 additional Common Crawl slices timed out with HTTP 504.

See [live review protocol](OPEN_DISCOVERY.md#live-catalogue-evaluation) and [owner setup](OPEN_DISCOVERY.md).
Owner-labelled precision, hosted behaviour and end-to-end browser acceptance remain unmeasured.

## Integrated app inventory

| Feature | Repo | Files | Status | Reason |
|---|---|---|---|---|
| Upload, crossing, world, motion, responsive controls | A | frontend/app/page.tsx, components/{Journey,World,Panel}.tsx under frontend, frontend/app/*.css | Present | Preserve the journey and reduced motion |
| Skill inventory, bookmarks, eligibility, two learning plans and progress | A+B | frontend/components/{Dashboard,Roadmap,LiveResults}.tsx, api/workspace.py, pilot/learning_resources.py | Present | Persist answers and tasks by owner and confirmed profile |
| Explore demo | A+B | frontend/lib/mock-data.ts, frontend/app/demo-profile, ops/seed.py, compose.yaml | Present | Explicit isolated demo only, remove automatic seed from normal startup |
| Company, keyword, city, dated and undated listings, LinkedIn links | A | frontend/app/alerts/page.tsx | Present | Query the common index |
| Watchlist, desktop opt-in, 30-minute checks, 200 matches, deadlines | A+B | frontend/app/alerts/page.tsx, pilot/phase4.py, worker/runner.py, api/workspace.py | Present | Replace shared browser storage with owner-scoped events |
| Phone and scheduling | A | ops/job_alert.py | Present | Restrict optional companion privileges and avoid another index |
| PDF limits, errors and missing text | A+B | backend/jobbloom/{limits,api/resumes,services/resumes,providers/pdf}.py, api/extraction.py | Present | One bounded parser and one review path |
| DOCX, TXT, OCR, edits, revisions, evidence | B | core/resume_profile.py, api/extraction.py, api/workspace.py, pilot/profile_app.py | Present | Require confirmation before matching |
| Directory and feed adapters | A+B | backend/jobbloom/providers/{employers.json,jobs.py,directory_jobs.py}, pilot/career.py | Present | Preserve Workday, SmartRecruiters, Oracle, Amazon and Google alongside Greenhouse, Lever and Ashby |
| Separate board cache and skills-only ranking | A | backend/jobbloom/services/matching.py, providers/jobs.py under backend/jobbloom | Deferred | Shared catalogue and eligibility ranking supersede the parallel cache |
| MiniLM, FTS5, aliases, fallback and eligibility | B | pilot/retrieval.py, core/matching.py, pilot/job_description.py | Present | Explain both conflicts and missing evidence |
| Tavily, Brave, snapshots, source health and operator review | B | pilot/web_discovery.py, pilot/career.py, api/snapshot.py, pilot/templates/sources.html | Present | Preserve optional discovery and restricted refresh |
| Saved and dismissed roles, kits, versions, restore, tracker and DOCX | B | pilot/applications.py, api/workspace.py, frontend/app/tracker | Present | Private workflows remain available. Pilot pixel restyling is deferred |
| Agenda, deadlines and ICS | B | pilot/calendar_view.py, frontend/app/agenda, api/workspace.py | Present | Keep account-specific exports |
| Pasted notices, EML, CSV, inbox and Gmail consent | B | pilot/integrations.py, pilot/gmail_integration.py, api/connections.py | Present | Preview before import |
| Login, Google OAuth, sessions, CSRF, throttling | B | pilot/google_login.py, api/security.py, pilot/release_limits.py, pilot/profile_app.py | Present | Enforce one identity boundary |
| Practice, coach and optional Ollama | B | pilot/coach.py, pilot/ai_gateway.py, frontend/app/practice | Present | Require consent and ground drafts in evidence |
| Export and deletion | B | core/privacy.py, api/workspace.py, pilot/profile_app.py | Present | Reauthenticate and remove new owner records |
| Metrics, billing and optional export | B | pilot/pilot_metrics.py, api/billing.py | Present | Disabled or sandbox only |
| Preview, studio and Jinja presentation | B | frontend/app, frontend/next.config.mjs, pilot/templates | Present | Legacy Jinja screens remain accessible; pixel restyling is deferred |
| SQLite and PostgreSQL | B | pilot/profile_app.py, api/postgres.py, migrations/versions | Present | Verify isolation, upgrade and downgrade separately |
| Browser, parser, account isolation and CI | A+B | backend/tests, frontend/tests, tests, frontend/journey.spec.mjs, .github/workflows | Present | Require fresh-clone testing across both modes |

## Deferred work

| Feature | Status | Reason |
|---|---|---|
| Pilot tracker, agenda, coach, inbox, privacy, kit editor and sources screens in pixel style | Deferred | Existing Flask screens cover those workflows. The merge prioritized CI and data integrity. |
| SQLite private API parity and account migration | Deferred | SQLite pilot and PostgreSQL studio maintain separate identities and stores. |
| Full live source, OCR, OAuth, desktop OS and phone delivery verification | Deferred | These checks require optional software, accounts or live provider access. |
| Manual accessibility and hosted pilot acceptance | Deferred | Requires manual review and a separate acceptance pass. |

The PostgreSQL 16 rehearsal covers upgrade, downgrade and re-upgrade, concurrent notification claims and two-account isolation. Browser and deployment results are recorded in [HANDOFF.md](HANDOFF.md).
