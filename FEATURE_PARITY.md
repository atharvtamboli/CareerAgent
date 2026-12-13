# Feature inventory and parity gates

A = JobBloom d893b5c. B = CareerAgent 456f391. Each row is pending integrated verification. Actions describe the proposed merge. Paths are relative to the respective checkout.

| Feature | Repo | Files | Action | Reason |
|---|---|---|---|---|
| Upload, crossing, world, motion, responsive controls | A | frontend/app/page.tsx, components/{Journey,World,Panel}.tsx under frontend, frontend/app/*.css | Keep | Preserve the journey and reduced motion |
| Skill inventory, bookmarks, eligibility, two learning plans and progress | A+B | frontend/components/{Dashboard,Roadmap,LiveResults}.tsx, api/workspace.py, learning_resources.py | Merge | Persist answers and tasks by owner and confirmed profile |
| Explore demo | A+B | frontend/lib/mock-data.ts, frontend/app/demo-profile, ops/seed.py, compose.yaml | Replace | Explicit isolated demo only, remove automatic seed from normal startup |
| Company, keyword, city, dated and undated listings, LinkedIn links | A | frontend/app/alerts/page.tsx | Keep | Query the common index |
| Watchlist, desktop opt-in, 30-minute checks, 200 matches, deadlines | A+B | frontend/app/alerts/page.tsx, phase4.py, worker/runner.py, api/workspace.py | Merge | Replace shared browser storage with owner-scoped events |
| Phone and scheduling | A | scripts/job_alert.py | Replace | Restrict optional companion privileges and avoid another index |
| PDF limits, errors and missing text | A+B | backend/jobbloom/{limits,api/resumes,services/resumes,providers/pdf}.py, api/extraction.py | Merge | One bounded parser and one review path |
| DOCX, TXT, OCR, edits, revisions, evidence | B | core/resume_profile.py, api/extraction.py, api/workspace.py, profile_app.py | Keep | Require confirmation before matching |
| Directory and feed adapters | A+B | backend/jobbloom/providers/{employers.json,jobs.py,directory_jobs.py}, career.py | Merge | Preserve Workday, SmartRecruiters, Oracle, Amazon and Google alongside Greenhouse, Lever and Ashby |
| Separate board cache and skills-only ranking | A | backend/jobbloom/services/matching.py, providers/jobs.py under backend/jobbloom | Drop | Avoid diverging job lists and eligibility decisions |
| MiniLM, FTS5, aliases, fallback and eligibility | B | retrieval.py, core/matching.py, job_description.py | Keep | Explain both conflicts and missing evidence |
| Tavily, Brave, snapshots, source health and operator review | B | web_discovery.py, career.py, api/snapshot.py, templates/sources.html | Keep | Preserve optional discovery and restricted refresh |
| Saved and dismissed roles, kits, versions, restore, tracker and DOCX | B | applications.py, api/workspace.py, frontend/app/tracker | Merge | Use existing private workflows with pixel controls |
| Agenda, deadlines and ICS | B | calendar_view.py, frontend/app/agenda, api/workspace.py | Merge | Keep account-specific exports |
| Pasted notices, EML, CSV, inbox and Gmail consent | B | integrations.py, gmail_integration.py, api/connections.py | Keep | Preview before import |
| Login, Google OAuth, sessions, CSRF, throttling | B | google_login.py, api/security.py, release_limits.py, profile_app.py | Keep | Enforce one identity boundary |
| Practice, coach and optional Ollama | B | coach.py, ai_gateway.py, frontend/app/practice | Keep | Require consent and ground drafts in evidence |
| Export and deletion | B | core/privacy.py, api/workspace.py, profile_app.py | Keep | Reauthenticate and remove new owner records |
| Metrics, billing and optional export | B | pilot_metrics.py, api/billing.py | Keep | Disabled or sandbox only |
| Preview, studio and Jinja presentation | B | frontend/app, frontend/next.config.mjs, templates | Replace | Retire each screen after workflow and accessibility parity |
| SQLite and PostgreSQL | B | profile_app.py, api/postgres.py, migrations/versions | Keep | Verify isolation, upgrade and downgrade separately |
| Browser, parser, account isolation and CI | A+B | backend/tests, frontend/tests, tests, frontend/journey.spec.mjs, .github/workflows | Merge | Require fresh-clone testing across both modes |

## Release evidence still required

Run a synthetic resume through confirmation, matches, save, one alert across two tabs, application creation, DOCX, ICS and deletion. Check a second account throughout. Test real feed ingestion separately without fixtures or user data. Verify keyboard operation, mobile layout and reduced motion. Record exact commands, versions, skips and failures before marking any row complete.
