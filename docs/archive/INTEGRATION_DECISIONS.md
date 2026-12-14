> Archived integration-era record (December 2026). Current status: [FEATURE_PARITY.md](../FEATURE_PARITY.md), [MIGRATION_NOTES.md](../MIGRATION_NOTES.md), [HANDOFF.md](../HANDOFF.md).

# Integration decisions and limits

The requester confirmed permission for JobBloom code and assets and authority for CareerAgent in this session. JobBloom had no license grant in the inspected tree. CareerAgent reserves rights. No general distribution grant is inferred. Preserve third-party notices.

## Target architecture

1. Keep one FastAPI process on 8000. Next on 3100 proxies same-origin /rest to /api/v1 using CAREER_API_ORIGIN. Reserve CAREER_PILOT_ORIGIN for internal Flask on 5050. Move /alerts out of Flask rewrites. Use one consistent hostname for cookies and callbacks.
2. Keep the existing PostgreSQL studio contracts. SQLite pilot and PostgreSQL accounts currently have different identifiers, sessions and deletion scopes. Never link them by email. A SQLite private API adapter must be tested before switching pilot accounts. Roll back by restoring the previous web image and database backup.
3. Target Python 3.11 and Node 22 as in CI. Use B pins for FastAPI 0.168.0, Uvicorn 0.56.0, HTTPX 0.29.0 and pypdf 7.3.0 over A 0.165.2, 0.55.0, 0.28.1 and 6.21.4. Keep Pydantic 2.14.4 and multipart 0.0.34. Use B Next 16.5.1, React 19.3.1, TS 5.9.3, ESLint 10 and Playwright 1.66 with A fonts and icons. Regenerate the lockfile and verify compatibility.
4. Extract in RAM, save pending evidence only for consenting authenticated users, review and confirm through the profile API. Never rank unconfirmed facts. The existing bucket name is review. Render it separately as eligibility review. Show excluded conflicts separately. Split recommended roles by evidenced skill coverage into ready, short gaps and larger gaps. Skill gaps alone cannot exclude a role.
5. Use one catalogue per storage mode. Directory inspection found 98 boards for 97 employers and 50 careers-only companies. Keep B identifiers for overlapping sources. Keep the hosted approval list explicit. Use actual publication dates only, never ingestion time.
6. Use the existing alert key (owner, company, job_id, kind, marker) and atomically claim desktop delivery. Keep watchlist state on the account. Apply Alembic upgrade head before new clients. Downgrading to 0003_billing loses added preferences and delivery history. Export and back up first.
7. The original companion already checks SHA-256 for both files at fdca373e57baea80aebeb22ed9ecb1439efde46e. Retain pinning only with an isolated environment, explicit opt-in, no inherited app secrets and no elevated scheduler. Do not enable unreviewed upstream execution.

## Release gates

See INTEGRATION_FEATURE_PARITY.md. A migration plan is not evidence of a completed migration. Baseline release_checks.py passed 11 tests before application changes on Windows Python 3.11.9.

## Implemented boundaries

The integration includes retro-ayush's 456f391 changes to core imports, storage configuration, security headers and body limits. Streaming PDF routes have their own 5 MiB file and 64 KiB multipart allowance. Other API requests retain the existing limit. PDF uploads use /api/v1/resumes/review with consent and session headers. TXT and DOCX continue through /api/v1/me/resume. Standalone extraction has no persistence. Review stores draft evidence until confirmation, replacement or deletion.

The public board registry contains 120 distinct company keys after combining both sources. SQLite keeps FTS5. The hosted API uses PostgreSQL text ranking, optional local MiniLM and shared role and eligibility rules. Initial candidate ranking is capped at 1,000 and each dashboard bucket at 50. The PostgreSQL studio now supplies the pixel workspace. No automatic SQLite account transfer occurs. The old Next-to-Flask proxy was removed. Pilot-only features still require the legacy pilot.

The optional phone helper verifies SHA-256 ae2f6a8e015772f6e5626675e5117200b51d63a330fd9cb0860c70b5e6099a54 before loading the pinned revision in an isolated Python interpreter. Its working directory is temporary. The child receives no account cookie, database address or application environment. It only calls notify_ntfy. No upstream scheduler is installed. Interpreter isolation is not an OS sandbox. Use a non-admin account. The original matching-cache tests targeted a removed service and were replaced by catalogue, ranking and isolation checks. The demo remains isolated.

For rollback restore a consistent pre-migration backup and matching release. Downgrading 0004_journey removes posting timestamps, notification claims, watchlists and progress. Never reuse a seeded test volume as a live store.

## Consolidation of existing branches

The migration/release-validation-cafa0c4 branch was already in main. The release-gates branch contained earlier versions of the isolation regression, nullable location handling and CI checks. Keep the later equivalents. The p0-p1 merge restores pilot backup, expiring previews, opt-in encrypted Gmail reconnection, optional PDFium OCR, worker lease checks, public listing details and mixed study-year eligibility. Its obsolete career_private snapshot schema conflicts with the active Alembic chain. Use api.snapshot instead.

All eight dependency branch histories are included. Both pypdf branches converge on 7.3.1. The Actions setup steps move to v7 and Node types to 26.6.11. npm rejected TypeScript 7.0.2 because @typescript-eslint/parser 8.75.0 accepts only TypeScript below 6.1. Keep 5.9.3 until the parser supports the newer API. NumPy 2.5.5 requires Python 3.12 or above. Keep 2.4.6 for Python 3.11.
