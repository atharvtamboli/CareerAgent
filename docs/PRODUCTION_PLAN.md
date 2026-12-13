# Production release ledger
Baseline ec243b8, 18 reachable commits. The parent folder is an unversioned pilot with private SQLite files. Work only in this clean clone. No hosted cutover, charges, automatic submissions, fabricated evidence or hiring predictions.

## Audit and architecture
Flask owns accounts, confirmation, private imports, ranking, kits, calendar, coach and data rights. Four Next pages proxy private reads. FastAPI and Alembic cover public keyset search only. Existing PDF layout and spacing repair, CSRF, basic headers, feed queue and limited isolation tests provide a baseline. Old audit references outdated package versions. Release workflow has separate catalogue, Python and Next jobs. No Docker CLI found on this host.
Target one HTTPS origin serving Next and /api/v1 FastAPI with OpenAPI contracts, pooled PostgreSQL catalogue and owner-scoped records, separate durable worker. Keep local Flask and SQLite until each row below is independently proven. Keep optional integrations off, require consent and link to sources.

## Ordered release gates
Unchecked means no release approval. Record evidence and commit IDs as work lands.
- [ ] 1 Security. Rotation, history scan, locks, audits, request validation, production policy, logs and probes. Risk of exposed historical provider credentials.
- [x] 2 Data. Alembic, full-text index, vector fallback, transactional two-user migration, checksums and restore. Risk of orphan history and stale sessions.
- [ ] 3 API. Typed contract, session and object isolation matrix. Risk of cross-user identifiers.
- [x] 4 Extraction. OCR and 30 labelled fixtures, confidence, manual confirmation and offline fallback. Risk of false academic dates.
- [x] 5 Ranking. 200 labelled pairs, conflict rate, precision and bucket accuracy, canonical identity and expiry.
- [x] 6 Reliability. Durable leases, approved sources, retries, deduped alerts, restart and 72h simulation.
- [ ] 7 UI. Parity, 360px and desktop Playwright, axe and manual AA review.
- [ ] 8 Sandbox. INR checkout, verified events, cancellation, refund and access tests. No real keys.
- [ ] 9 Delivery. Compose seed, CI, monitoring, restore and rollback, load results, policy drafts and staging instructions.
- [ ] 10 Cleanup. Package boundaries, docs, coverage >=80% per critical domain, clean clone CI.

## Parity checklist before retirement
- [ ] Password and Google identity, logout and session invalidation
- [x] Upload, edit, confirm, evidence and history
- [ ] Search, filters, eligibility reasons, detail, discovery and employer link
- [ ] Save, dismiss, digest, alerts, reminders, calendar and ICS
- [x] Kit edit, review, version restore, DOCX and tracker
- [ ] Consent, campus, pasted mail, EML, Gmail selection and revoke
- [ ] Practice, coach, task progress and optional generation
- [x] Reauthenticated export, deletion and stale session denial
- [ ] Operator sources, approvals and refresh

Owner gates include provider rotation, live Google verification, student pilot, legal approval, billing activation, domain and hosting. Do not enable paid services.

### 1 Foundation evidence
Gitleaks 8.30.1 git --redact --log-opts="--all" scanned 18 commits, 610093 bytes, no leaks. pip-audit --local reported no known vulnerabilities for the base API and test environment. npm audit found 0. Next 16.5.1 built seven static outputs. unittest discovery with pattern *.py ran 14 tests, 13 passed, disposable Postgres skipped. Fixed a Windows SQLite handle leak in the test. Direct packages pinned. Legacy Flask forms still use their original validators. Optional embeddings were not installed or audited. Request logs use an allowlist, run uvicorn with --no-access-log. Production must remain closed until private route validation and parity pass.

### 2 Data evidence
Foundation landed as bd4b289. On native Windows PostgreSQL 19, discovery ran 14 tests in 9.048s, OK with no skips. Rehearsal applied both Alembic revisions on an empty database, retried catalogue imports, migrated two students with distinct application versions, proved dry-run rollback, duplicate replay, cascading deletion, backup restore, checksum refusal and retry. Owner FKs and indexes cover private records. Calendar is derived from tasks, notices, follow-ups and reminders. Use PostgreSQL GIN text search and deterministic ranking without pgvector. Regenerate optional vector caches locally.

Freeze pilot writes. Set DATABASE_URL to postgresql+asyncpg://... for a fresh isolated target. Run alembic upgrade head then python -m api.snapshot migrate profiles.sqlite career.sqlite search.sqlite --dry-run and repeat without --dry-run only after reviewing counts. Use python -m api.snapshot backup /protected/before.snapshot on an encrypted volume outside Git. Restore to an empty migrated database with python -m api.snapshot restore /protected/before.snapshot --dry-run and repeat without --dry-run. Keep source stores read-only until acceptance. Rollback before new writes by reverting the database pointer or returning to the frozen pilot. After new writes, freeze and reconcile deltas first. Never merge into a populated destination. Secrets, sessions, transient limits, raw search cache, schema markers and derived vectors are intentionally excluded. This application snapshot loads tables into memory and is for pilot scale. Use provider backups for point-in-time recovery.

### 3 Private API evidence
Data revision c7c5e24. Native PostgreSQL suite 14/14 in 13.834s including nested workspace checks. Generated docs/openapi.json and frontend/lib/api.d.ts via openapi-typescript 7.13.0, tsc --noEmit passed. Auth uses opaque session hashes. Require X-Career-Request 1 on writes. Verified consent rejection, upload, confirmation, matches, saved reminder, ICS, kit editing and DOCX, imports, coach tasks, owner checks on foreign kit reads/writes/downloads and task writes, password checks, deletion and invalidated sessions. No cutover. Private Next proxy still targets Flask. Full parity remains open for Google/Gmail session migration, discovery, digest, version restore, import preview, operator mutations, advanced filters and exhaustive endpoint coverage. Preserve those reference flows pending equivalent tests. PostgreSQL matches currently rank at most 1000 recently seen rows. Generated types cover inputs, many responses still need schemas.

### 4 Extraction evidence
API commit 529b560. 16/16 tests in 22.191s on PostgreSQL including Tesseract 5.5.4 image-only PDF and 150/150 exact field matches on 30 synthetic CVs (10 each PDF, DOCX, TXT). Fields tested were education, year, experience, skills and projects. Templates vary section order, graduation labels and content. These are template regressions, not independent accuracy estimates. Confidence is a literal text overlap heuristic. Confirm manually. Install requirements-test.txt for tests, requirements-ocr.txt plus Poppler pdftoppm for scans. Set CAREER_TESSDATA to the directory containing eng.traineddata (tested SHA256 7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2). No weights shipped. Local AI remains off by default. Added Playwright and axe dev dependencies for the requested design pass.

### 5 Matching evidence
Extraction ca0e4c3. Ran 17 tests in 16.453s OK. python -m unittest discover -s tests -p ranking_checks.py generated 24 synthetic profiles with 10 labelled jobs each. P@3 1.00 (72/72), exact bucket accuracy 240/240 and conflict recommendations 0/120. Repeated templates cover cohort, discipline, experience, strict location and ambiguous conditions. These are in-sample deterministic checks. Independent employer labels and out-of-sample evaluation remain necessary. Tracking params no longer collapse distinct job IDs. Strict location mismatches now appear under excluded. Reference feeds retire missing jobs on accepted refresh. PostgreSQL expiry is part of the worker step.

### 6 Worker evidence
Ranking 19fad76. 17 tests OK in 18.875s. tests/soak.py advanced the database worker through 72 simulated hours in five-minute increments with 13 fetch attempts, 1 injected failure (7.69%), successful retry, 180629 peak traced Python bytes and 0s maximum scheduled lag. Two profiles received exactly two total match notifications. This does not measure real wall time, RSS or contention. Run python -m worker.runner with DATABASE_URL. CAREER_APPROVED_SOURCES is a comma-separated subset of built-in boards, empty by default. Check employer permission and applicable limits before enabling each. Six-hour refresh interval, exponential retry, five-minute leases, seven-day stale cutoff, SIGTERM drain. Dashboard health via /api/v1/sources. Forced crash and concurrent consumers still need independent drills.

### 7 Student interface
Worker 7046da6. 17 tests passed in 22.704s. Next production build succeeded. Playwright Chrome desktop 1360 and mobile 360 passed search, registration, consent by deliberate upload, review, confirmation and personalized match. Axe WCAG 2.1 A/AA tags checked Explore, account and matches at both widths. Initial test exposed a mismatched accessible link label and duplicated synthetic employer refresh, both corrected. To reproduce run python tests/browser_server.py, build and start Next on 13001 with CAREER_PILOT_ORIGIN=http://127.0.0.1:15051 and CAREER_API_ORIGIN=http://127.0.0.1:18001. Set TEST_ORIGIN=http://127.0.0.1:13001 and run npx playwright test in frontend. Flask form routes remain in use. Full Next parity and manual accessibility review remain open.

### 8 Payments evidence
UI d8474ce. Stripe test-only one-time practice JSON export. Existing workflows remain free. No vendor requests made. Leave STRIPE_TEST_KEY, STRIPE_TEST_WEBHOOK and CAREER_TEST_INR_PAISE empty to disable checkout. Tests used simulated 9900 paise (no approved price), mocked hosted sessions, invalid signatures, signed completion, replay, refund, delayed delivery and cancellation. 17 tests OK in 28.479s. Real sandbox provider and account UI integration remain open. Coverage at this point workspace 88%, matching 69%, legacy privacy 64%.

### 9 Delivery candidate
Sandbox commit cafa0c4 passed GitHub pilot, frontend and postgres jobs. Local Locust 2.48.0 ran 2 synthetic users over 15 seconds, 46 requests with zero errors. p95 login 320 ms (6), registration 687 ms (2), matches 39 ms (20), openings 150 ms (16). This measures a tiny local catalogue. Docker unavailable on the Windows host. A workspace reset then invalidated Windows sandbox paths during additional tests. The new Flask deletion test needed a fresh CSRF token after registration. Corrected the fixture to visit privacy before posting. Use GitHub CI on a temporary validation branch to verify this candidate before promotion. Remaining requirements include enforced branch protection, hosted monitoring and staging verification.


### 10 Package and release checks
Delivery commit 44c2b0f passed all five jobs on the validation branch, including Compose startup, seeded catalogue, browser tests, PostgreSQL migration and restore, and the Gitleaks scan of 35 reachable commits. Local execution recovered. Moved matching, privacy and résumé heuristics into core with compatibility imports. Kept Flask workflows pending parity. Added privacy and terms templates, a reserved-rights notice pending owner licensing, deployment instructions, optional request-ID-only monitoring, and stricter CI formatting, coverage and lint gates.

Local PostgreSQL 19 with OCR enabled ran 21 tests in 27.130s, OK, no skips. Coverage report measured core/matching.py 87%, core/privacy.py 98%, api/workspace.py 91% and api/billing.py 76%. These are module-level results. Python formatting checked 19 files. Mypy checked four files. TypeScript and ESLint completed. npm audit found zero vulnerabilities. The final revision must pass the same GitHub jobs before promotion.

Outstanding engineering gates include native Next private screens, remaining private API parity including provider adapters, exhaustive route authorization and manual accessibility reviews, multi-worker crash/lag testing, full legacy input review, and hosted sandbox verification. No public enrollment. Branch checks must also be required in repository settings. Owners retain provider approvals, real student consent, legal review, hosting, domain and live billing.

### Provider and lifecycle follow-up
c722418 passed all five GitHub jobs and was promoted. Added version restoration as an unreviewed draft, owner-specific profile history and alert reads, and permission-checked scheduling. New provider endpoints under /api/v1/connections use separate PKCE flows. Link a matching verified Google identity while signed in with a password first. Gmail requires explicit connect, search and preview consent. Confirm a preview separately via /me/imports. Temporary grants expire in memory and require single-instance routing. The owner must register CAREER_GOOGLE_LOGIN_CALLBACK and CAREER_GMAIL_CALLBACK ending in /api/v1/connections/google/callback and /api/v1/connections/gmail/callback respectively. Identity and selected mail tests use mocked provider responses only. The local suite passed 21 tests in 25.191s. Matching 87%, privacy 98%, workspace 90%. New API adapters do not yet replace the reference user interface.


### PostgreSQL interface acceptance
Provider commit dce5fc5 passed the five CI jobs. New workspace at /studio/account uses /rest mapped to FastAPI /api/v1. The original private UI remains available for comparison. Native pages cover accounts, manual profile confirmation, evidence, role search, job detail, saved roles, drafts, versions, follow-up, agenda, tasks, alerts, imports, privacy, sources and test billing. The first employer-detail lookup failed for punctuation in a synthetic employer name. Changed the lookup to query parameters. Local tests then passed 21/21 in 29.599s with OCR and native PostgreSQL. The four Playwright cases passed in 2.4 minutes, both original and PostgreSQL journeys at 1360 and 360px. The PostgreSQL path covered registration, upload, confirmation, match, job detail, preparation, review, DOCX download and deletion. Tested axe tags on the kit editor in addition to the three reference views. Final display labels and timestamps passed tsc and ESLint and require the same CI rerun.

Remaining release risks supersede earlier partial status notes. Do not retire Flask or SQLite until discovery, all advanced filters, notification preferences, inbox review, provider and operator parity pass written acceptance. The evidence above does not establish exhaustive object isolation, WCAG conformance, live provider behavior, multi-replica recovery or representative student accuracy. Keep public production closed pending these checks.

### Release evidence and remaining gates

[7155b35](https://github.com/atharvtamboli/CareerAgent/commit/7155b35) passed [Compose and integration](https://github.com/atharvtamboli/CareerAgent/actions/runs/49073125397) and [release checks](https://github.com/atharvtamboli/CareerAgent/actions/runs/49073125395) before promotion. The public Next callback paths are under /rest as described in OPERATIONS.md. Use /api/v1 only for direct API routing.

- [x] Added employer, workplace and internship filters with cursors bound to the search. Workplace uses explicit title or location text. Other arrangements can be missed.
- [x] Added account-specific notification preferences, purchase records in private export and saved-role deadline alerts within three days. Verified opt-out and deduplication.
- [x] Simulated a worker interruption after claiming a task. No reclaim at 299 seconds. Recovery succeeded at 301 seconds with no extra match notifications.
- [x] Local tests including PostgreSQL migration, restore, isolation and OCR ran 21 tests in 25.683s, OK. Module coverage measured matching 87%, privacy 98%, workspace 91%, billing 77%. The 72-hour simulation recorded 13 attempts, one injected error, 66,039 peak traced bytes and zero seconds of maximum simulated lag. Synthetic evaluation matched 150/150 fields and 240/240 buckets with precision@3 of 1 and 0/120 conflict recommendations.
- [ ] Verify discovery, remaining filter and reminder behavior, imports, coach, Google and operator actions against Flask. Keep the stores separate. Review every legacy input and owner boundary, complete keyboard and screen reader testing, and test concurrent workers under realistic load.
- [ ] Verify sandbox redirects, refunds and provider events with real test accounts, configure required GitHub checks and run a hosted rehearsal. Retain the legacy modules until parity permits removal. No public deployment approved.
