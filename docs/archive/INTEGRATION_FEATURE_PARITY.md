> Archived integration-era record (December 2026). Current status: [FEATURE_PARITY.md](../FEATURE_PARITY.md), [MIGRATION_NOTES.md](../MIGRATION_NOTES.md), [HANDOFF.md](../HANDOFF.md).

# Feature inventory and parity gates

A = JobBloom d893b5c. B = CareerAgent 456f391. Actions record the merge decisions. The evidence checklist below distinguishes verified behavior from remaining work. Paths are relative to the respective checkout.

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

## Evidence from the integration branch

- [x] 23 PDF and transport cases passed under pytest. The worker executes in a dedicated subprocess with bounded input, deadline and no disk spool.
- [x] 11 baseline release checks passed. A wider run executed 22 unittest cases with two skips. A separate PostgreSQL 19 rehearsal passed after fixing worker startup and the position of a signed-in assertion.
- [x] Two accounts, profile confirmation, saved role, worker match, repeated notification claims returning 1 then 0, application versions, DOCX, ICS, export, deletion and account isolation are exercised by tests/workspace_checks.py via tests/postgres_rehearsal.py.
- [x] 13 Chrome journey cases passed, including six viewport layouts and reduced motion. One alert UI test used mocked responses. Two workspace browser tests passed with a disposable seeded store. Browser runs preceded the final origin cleanup. Repeat them on the release image.
- [x] Live worker snapshot contained 551 Cloudflare, 309 Palantir and 20 Razorpay jobs. A throwaway profile based on a generated PDF with edited skills produced 38 listings and two plans. The smoke run bookmarked a role, exported ICS, created an application, read the feed and deleted the account. Counts vary over time.
- [x] Next build, typecheck, lint, pip check and npm audit ran locally. The static export opened under /CareerAgent/, displayed four demo roles and filtered employers to Razorpay. GitHub also built and uploaded the artifact.
- [ ] Verify fresh Docker startup and CI on Linux. The Windows host lacked Docker. PostgreSQL tests used an isolated native server.
- [ ] Finish SQLite private API parity. The Next workspace uses PostgreSQL. Flask still owns independent pilot-only screens and private data. Its web discovery, operator tools and metrics need full pixel equivalents.
- [ ] Verify every source adapter, cross-provider deduplication, freshness and feed approval. Only three live sources were exercised. Remote provider credentials, phone delivery, desktop OS delivery and OAuth callbacks were not tested.
- [ ] Complete a manual accessibility review, test simultaneous notification claims and delivery failures, and review session handling for phone delivery. Skill confirmations affect the inventory. Re-ranking still uses the confirmed profile.
- [ ] Complete a hosted pilot, legal review and deployment acceptance. No production release is claimed.


## Additional branch regressions

- [x] The combined suite ran 28 unittest cases against disposable PostgreSQL, including Gmail reconnection with mocked providers, preview expiry, lease replacement, SQLite WAL backup, public opening details and mixed study-year criteria. 26 passed and the two OCR tests were skipped because the optional local engines were not configured.
- [ ] Exercise both optional OCR engines with installed Tesseract and review the hosted Gmail flow with a real consent grant.
