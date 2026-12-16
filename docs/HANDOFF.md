# Merge handoff

- CI and Pages triage: release and production checks passed on the merge commit. Pages rerun found duplicate artifacts; main now names the artifact by run attempt on both upload and deploy. Deployment verification is pending.
- PostgreSQL rehearsal: Release checks passed upgrade, downgrade, re-upgrade, concurrent notification claiming and two-account watchlist and alert isolation on PostgreSQL 16.
- Optional phone companion: removed remote execution and replaced it with a direct ntfy request that sends only the count. Live delivery was not tested.
- Local startup: consolidated the root environment example and documented the Compose command for all four processes. Flask is published on loopback port 5050.
- Documentation: added feature parity and migration notes under docs/. Pixel restyling for tracker, agenda, coach, inbox, privacy, kit editor and sources is deferred.
- Chrome Playwright: 32 tests passed in Production checks run 49166949506 against the Compose stack.
- Live demo: Pages deployed the synthetic static export from main. The public HEAD request returned HTTP 200 in run 49167320661.
- PR #10 candidate-only adapters formatted for CI. Registry input mherzog4/job-boards MIT da7885cff552c513319318f2f31ed23f049f426e. CC BY-NC aggregator excluded.
- Registry 0005 upgraded/downgraded locally. Run python -m ops.registry ../boards/boards.seed.json from pinned checkout then python -m worker.review 60. Ashby robots 401 stays pending.
- Windows extraction skips unsupported preexec_fn. Local unittest suite 32 passed, 3 skipped. PR 10 merged after green CI.
- Worker 0006 tested locally. Run python -m worker.catalogue 10 after migration and validation. Hourly Action needs DATABASE_URL secret. Local lifecycle regression passed.
1. Main 2ef837b Production checks 49868307000 and Release checks 49868306872 passed.
2. Public API retry approved 27 Ashby and 0 Lever. Eight Ashby and four Lever unresolved.
3. CC-MAIN-2026-47 returned 303 Ashby slugs and four 504s. Top 50 in docs/OPEN_DISCOVERY.md. Batch validation ongoing. No page content retained.
4. Added secret guard, ten-request cap, timeout, monthly branch heartbeat and 8 KiB descriptions. Workflow parsed locally. No deployment.
5. Forty synthetic labelled vacancy pairs returned 20 true positives and zero false positives. Unknown identities stay separate.
6. Apply 0007_search before serving. Six local PostgreSQL API smoke requests returned 200 and frontend typecheck passed. Remote flags and apply URLs populate on refresh.
7. Synthetic relevance fixture with 40 queries returned 47 true positives, zero false positives and zero misses.
Windows follow-up. Isolated PostgreSQL import, API and migration downgrade and upgrade rehearsal passed.
3 follow-up. Greenhouse retry found 95 slugs. All 472 candidates reviewed. 120 approved boards, 89 named employers, 13941 jobs. 352 rejected. See docs/OPEN_DISCOVERY.md.
Phase 3.1 Main ccf2d42 release 49873790758 and production 49873790769 passed.
Phase 3.2 See the initial name audit in git history. 90 named boards, 89 distinct names, 30 legacy unverified. Migration 0008 exercised locally.
Phase 3.3 Revalidated 268 prior missing-name Ashby boards, approved 268 with 9887 postings and zero rejected. Slug labels remain unverified.
Phase 3.4 Workable Persado returned one posting and SmartRecruiters returned two on live JSON probes. Pagination and partial-response tests passed.
Phase 3.5 All 12 prefix queries for Lever Workable SmartRecruiters returned 504 across CC-MAIN-2026-47 and 43. No new slugs. Retry python -m ops.cdx_retry.
Phase 3.6 Tested 44 curated names. Five exact matches with 325 jobs including 172 India labelled and 24 remote. 0009_places added. No inferred countries.
Phase 3.7 Exported 100 merged plus 100 near pairs and 400 results across 20 queries. No labels yet. HEAD sample 136 direct and 64 redirects of 200. Score with python -m ops.live_eval score.
Phase 3.8 See docs/OPEN_DISCOVERY.md. 391 approved boards, 92 distinct named employers, 24077 listings, 497 India labels and 9157 remote. Precision unmeasured. No deployment.
- Portfolio 1 — Main Release and Production checks were green on 1b9d082 (49880933908, 49880933788). The last failed Pages run (49159823022) had duplicate artifacts, already fixed by 29adcd2 and verified by 49876675511. Locally, fresh Python 3.12 fixture tests passed (24) and npm ci plus npm run build succeeded.
- Portfolio 2 — Consolidated project documentation and removed the obsolete OpenAPI export. No open PRs. Eight merged branches remain because the connected GitHub tools lack ref deletion and the browser was signed out. Clean clone of 311f63a with a fresh Python 3.12 venv and npm ci built Next.js and ran PostgreSQL 16.16, migrations, fixture seed, Flask (200), FastAPI /readyz (200), worker (running with live sources disabled), and Next.js (200) as native processes. Gunicorn's optional control socket was denied by the sandbox. Docker is absent locally. CI stack 49880933788 ran the Compose startup with fixture overrides.
- Portfolio 3 — Added third-party attributions and recorded the project permission status. TODO: owner to choose a licence and get written permission from the JobBloom author.
- Portfolio 4 — npm audit reported zero vulnerabilities, pip check found no broken requirements, and pip-audit found no known vulnerabilities in the fresh Python environment. Redacted Gitleaks 8.30.1 scanned all fetched branch, tag and PR-head history with merge diffs and found no leaks. No rotation item identified. Security, boundary and upload checks passed locally (32 tests and 10 subtests). Reviewed upload caps, private no-store and CORS.
- Portfolio 5 — Rebuilt the README as a portfolio overview with CI links, startup, attribution and limitations. Rates were recalculated from the recorded local counts. No fresh live catalogue or destination checks were inferred from the archived measurements.
- Portfolio 6 — The existing Pages URL returned HTTP 200 and displayed its synthetic-data label. Built the static export locally and captured the landing screen and four rendered sample matches in Chromium. Replaced the upstream walkthrough GIFs with local captures. No deployment was triggered or configured.
- Portfolio 7 — Added the verified portfolio description, six résumé bullets, a 90-second demo script and release notes. The release tag must point to the main commit that passes both workflows.
