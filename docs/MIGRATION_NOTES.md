# Migration notes

CareerAgent main combines the Flask/SQLite pilot, the PostgreSQL studio and JobBloom’s pixel interface. Use Python 3.11 and Node 22. TypeScript 5.9.3 stays compatible with the ESLint parser, and NumPy 2.4.6 supports Python 3.11.

1. Back up PostgreSQL and the SQLite pilot separately before deploying. Preserve the account boundaries. The studio and pilot use separate IDs, sessions and deletion scopes.
2. Apply `alembic upgrade head` before starting the API and worker. `docker compose up --build -d` runs the migration service before starting the application.
3. Revision `0004_journey` adds `catalogue_jobs.posted_at`, `alert_preferences.journey` and `progress`, and `career_alerts.desktop_claimed`. Watchlists and claims are scoped to the authenticated owner. The PostgreSQL 16 CI rehearsal tests downgrade and re-upgrade as well as concurrent claims and two-account isolation.
4. To roll back, stop writers and restore the matching release and backup. A downgrade to `0003_billing` drops posting timestamps, journey preferences, progress and claim markers. Re-upgrading recreates those columns with defaults. Downgrading and re-upgrading cannot recover their values.
5. The optional phone companion calls the local claim endpoint and publishes the count to the configured ntfy topic. It keeps the session cookie on loopback. Use a private topic and an ordinary user account.
6. GitHub Pages exports the demo under `/CareerAgent/`. The studio and résumé uploads require the running app. See [feature parity](FEATURE_PARITY.md) for deferred work.

The [integration record](archive/INTEGRATION_DECISIONS.md) contains the original merge and dependency decisions.
