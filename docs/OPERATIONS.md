# Release and recovery

## Environment matrix

| Name | Configuration |
| --- | --- |
| CAREER_ENV | development seeds Compose. production requires HTTPS and a strong secret. |
| POSTGRES_PASSWORD | Replace the local demo default with a new URL-safe random password on a fresh staging volume. |
| DATABASE_URL | Private postgresql+asyncpg://user:password@host/db. Compose builds it automatically. |
| CAREER_TEST_DATABASE_URL | Empty disposable PostgreSQL database only. Never reuse a live target. |
| CAREER_SESSION_SECRET | Generate independently per environment per SECURITY.md. |
| CAREER_API_ORIGIN, CAREER_PILOT_ORIGIN | Server-only Next endpoints. Set during build and runtime. Compose uses api and pilot service names. |
| CAREER_OPERATOR_IDS | Comma-separated account IDs. Align separately in each store. |
| CAREER_APPROVED_SOURCES | Empty by default. Enable only authorized built-in boards by exact name. Verify terms and limits first. |
| CAREER_TESSDATA | Optional directory with eng.traineddata. Requires Poppler and requirements-ocr.txt outside the base image. |
| CAREER_LOCAL_MODEL, CAREER_LOCAL_AI_CONFIRMED | Optional local Ollama model and opt-in flag 1. Keep off by default. |
| GOOGLE_LOGIN_CLIENT_ID, GOOGLE_LOGIN_CLIENT_SECRET, GOOGLE_LOGIN_CALLBACK | Reference Google login. Separate GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET for selected mail. |
| TAVILY_API_KEY, BRAVE_SEARCH_API_KEY | Leave empty to disable external search. |
| CAREER_PUBLIC_ORIGIN, STRIPE_TEST_KEY, STRIPE_TEST_WEBHOOK, CAREER_TEST_INR_PAISE | Optional test checkout origin, test secrets and integer price. Never set live credentials. |
| SENTRY_DSN | Optional API error events with request ID only. Leave unset pending privacy approval. |
| FORWARDED_ALLOW_IPS | Read by uvicorn and, when set, enables Flask ProxyFix for the pilot. Set to the reverse proxy address (the web container or ingress) so address throttles see real clients: signed-in throttles are per account, but sign-in and anonymous OAuth starts are per address and would otherwise share one bucket behind the proxy. Required by compose.prod.yaml. Leave unset when the API is reached directly. |
| GMAIL_REDIRECT | Reference pilot Gmail callback. Production requires an HTTPS value registered with the Gmail client. |
| PILOT_DATA | Writable directory for the reference pilot's SQLite stores and search cache. Compose mounts /data. |


For the new workspace, configure CAREER_GOOGLE_LOGIN_CALLBACK and CAREER_GMAIL_CALLBACK with the public HTTPS origin and paths /rest/connections/google/callback and /rest/connections/gmail/callback. Register each redirect with its respective client. The public /rest prefix maps to /api/v1 internally. Link Google while signed in with a password first. Return to /studio/profile after the JSON success response. Mail tokens are temporary, single-process and never included in database backups. Allow each message separately, review its content and supply the original listing URL before import. The sandbox webhook path is /rest/billing/webhook. Verify delivery, refund and cancellation with test credentials before evaluating any pricing.

Inject optional values into the required service only. Do not mount a global secret file in the frontend. Disable raw access logging and limit total request bodies to 2162688 bytes at ingress. Protect the database network. Do not publish the pilot, worker or database directly.

## Production overlay

`docker compose -f compose.yaml -f compose.prod.yaml config` must succeed before any hosted start: the overlay sets CAREER_ENV=production, requires POSTGRES_PASSWORD, CAREER_SESSION_SECRET and FORWARDED_ALLOW_IPS, and unpublishes the api and pilot ports. The API refuses to start in production with the localdemo password, a weak session secret or a non-PostgreSQL DATABASE_URL, and does not serve /docs, /redoc, /openapi.json or the anonymous /api/v1/resumes/extract parser. Session cookies are issued as `__Host-career` in production, so the API must be reached over HTTPS at the site root.

## Staging on Render or an equivalent container host

1. Verify zero-cost capacity for all services including durable storage and worker uptime. If any resource requires spending, use local Compose only. No paid plan is authorized.
2. Provision a disposable private PostgreSQL target. Build the root Dockerfile targets api and worker from the same commit. Configure production secrets. Run alembic upgrade head once in the API image. Do not seed production.
3. Run the API behind TLS, monitoring /healthz for liveness and /readyz for database readiness. Budget up to 12 database connections per API process plus migrations and worker. Allow the worker 90 seconds to drain. Alert on readiness failures and delayed queue claims. Keep approved sources empty during rehearsal.
4. Until parity, use a private single-instance reference pilot with the api image and command `gunicorn --bind 0.0.0.0:5050 --timeout 60 ops.pilot:app`. Mount an encrypted volume writable by UID 10001 at /data. Build frontend/Dockerfile from repository root. Provide internal DNS api:8000 and pilot:5050 or replace both origins at build and runtime. Expose the frontend over HTTPS only.
5. Test with synthetic data. Verify both session boundaries, export, deletion, restored data and browser journeys. Never direct a production pilot to the mixed store setup.
6. Require pilot, frontend, postgres, integration and stack checks in branch rules. Review the workflow logs and image revision before promoting. Owner approval is required for provider permissions, domain, live billing, legal terms, data retention and enrollment.

## Backup and rollback

Freeze writes, halt workers and take a provider snapshot. Use `python -m api.snapshot backup /protected/before.snapshot` on an encrypted volume. Back up /data separately with Flask stopped. Restrict access to password hashes, evidence, drafts and notices. Record the application commit and Alembic revision.

Restore to an empty database at the same schema revision. Point DATABASE_URL to the restore target. Run `python -m api.snapshot restore /protected/before.snapshot --dry-run`. Review counts and digests. Repeat without the flag and compare synthetic exports. Reapply any subsequent erasures before returning a backup to service. Replace all application images together. Revert the database pointer while writes are frozen or reconcile deltas first. Revoke sessions and repeat smoke tests. Never downgrade the only copy.

## Performance rehearsal

Install locust==2.48.0 in a separate environment. Against an isolated seeded disposable stack run `locust -f ops/load.py --host=http://127.0.0.1:8000 -u 2 -r 1 -t 15s --headless --only-summary`. This creates synthetic accounts and is deliberately below the login throttle. Never point it at real student data.
