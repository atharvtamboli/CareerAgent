# Integrate JobBloom’s pixel journey with CareerAgent’s catalogue and private workspace

## Summary

Builds on retro-ayush’s 456f391. The Next.js app sends same-origin requests to one FastAPI service. The PostgreSQL workspace stores reviewed profiles, bookmarks, watchlists and progress. The worker supplies shared public listings and account-specific alerts. Flask remains an independent SQLite pilot.

## Review priorities

1. Inspect migration 0004_journey and api/snapshot.py together. Verify backup and downgrade on a disposable database. The new columns contain private watchlists and progress.
2. Check the multipart limits in api/bloom, per-session review and confirmation in api/workspace.py, and owner isolation in tests/workspace_checks.py.
3. Review the registry in career.py, three-source Compose defaults and the worker’s handling of publication dates.
4. Review the public Pages build separately. It only exposes the sample journey and employer directory.

## Test evidence

The Windows rehearsal used Python 3.11, Node 24 and PostgreSQL 19. Local results include 23 PDF cases, 13 journey browser cases, one alerts test, two desktop workspace tests and the PostgreSQL migration and isolation rehearsal. A generated profile exercised live matching against 880 postings from three companies. The static export displayed its four sample roles and filtered the directory correctly. See FEATURE_PARITY.md for limits.

## Remaining before release

Run Compose and Linux CI, review the hosted source allowlist, test optional external integrations with explicit consent, verify accessibility across all private screens and finish the remaining pilot-only features. Do not enroll real students or migrate their records based on this rehearsal alone.
