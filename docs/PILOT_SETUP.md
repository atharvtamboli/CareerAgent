# Local pilot setup and release gates

Decision (7 December 2026): local pilot first, Gmail OAuth and local AI, hosted deployment after pilot. Keep Visual Studio telemetry deferred; no additional timing run relying on that telemetry is authorized.

## Local AI

Install an Ollama model that fits the laptop's memory. Disable Ollama cloud features using `OLLAMA_NO_CLOUD=1` in the Ollama server environment and restart it. Verify its log reports `Ollama cloud disabled: true`. Set `CAREER_LOCAL_MODEL` to an installed local model name and `CAREER_LOCAL_AI_CONFIRMED=1` in the terminal running `python -m pilot.profile_app` only after confirming that local configuration. The optional coach calls the fixed loopback endpoint only, with bounded prompts and a per-request consent checkbox. The answer is a draft with the supplied evidence shown alongside it. Matching, eligibility and application tracking remain deterministic. A live model trial and independent groundedness evaluation remain required. See https://docs.ollama.com/faq for local-only configuration.

## Gmail OAuth

Create a Google Cloud project, enable Gmail API, configure an OAuth consent screen for testing, and add the pilot Google account as a test user. Create a Web application OAuth client and register exactly `http://127.0.0.1:5050/gmail/callback`. Configure `GMAIL_CLIENT_ID` and `GMAIL_CLIENT_SECRET` in the local launch environment; do not paste the secret into chat or commit it. Open Campus and inbox, enable import consent, and connect Gmail. Search for placement notices, choose one message and confirm the preview. Access tokens are held only in the web process until expiry or disconnect, and no background mailbox scanning is enabled. Disconnecting stops local access; revoke Google-side consent in Google Account settings if desired. Revoke imports to delete local stored notices.

Google documents `gmail.readonly` as a restricted scope. Public release requires the applicable verification and restricted-data review. Live OAuth callback, consent, message retrieval and revocation must be tested using an authorized test mailbox.

Session-only Gmail access remains the default. To offer persistent access, generate a separate encryption key with
`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
Set it as `CAREER_GMAIL_TOKEN_KEY` in the launch environment and store it outside the database and backups.
The student can then opt in on the Gmail page. CareerAgent encrypts the refresh token, renews access on explicit search or preview, and deletes the stored token on disconnect, import revocation or account deletion.
A key change requires reconnecting existing Gmail accounts. Set `GMAIL_CALLBACK` to the registered HTTPS URL for any hosted environment.

Unconfirmed import previews expire after 24 hours. The collection worker removes expired previews.
The Tavily cache prunes earlier days on the next search and uses a digest as its query key.
An operator can remove the cache database after stopping the app if local history needs to be cleared.

## 72-hour pilot soak

Run `python -m pilot.profile_app` and `python -m pilot.phase4 --watch` in separate terminals. Record start/end time and each source status, worker restart, source failure, recovery, notification duplicates and deadline correctness. Keep the laptop awake. Do not count a fixture test as 72 hours of field operation. Invite 10-20 consenting students from different branches and batches only after local privacy and accuracy checks pass. Collect independent relevance judgments and missed eligible postings without sharing private CVs.

## Hosted and commercial release

Hosting choice is deferred until local pilot results. Target one web service, one worker and managed PostgreSQL with owner isolation, HTTPS, encrypted backups, recovery and retention controls. SQLite is still the local backend. A PostgreSQL adapter/migration and production identity review must pass on an isolated copy before deployment.

Commercial pricing remains an experiment. Run `python -m pilot.pilot_metrics` for the aggregate local snapshot, or `python -m pilot.pilot_metrics --monthly-cost-inr 500` to model cost per registered student using an explicitly supplied hypothetical monthly cost. Record per-student source requests, model runtime, storage, hosting, support and eligible matches; use real pilot measurements before setting a price. The proposed INR 99/month is a hypothesis. Billing, refunds, entitlements, payment-provider approval and source redistribution permission are release gates, not active payment features. No paid external resource has been created.

## Remaining acceptance checklist

| Area | Next acceptance evidence |
| --- | --- |
| A1-A6 sources | Expand branch coverage using verified and permitted employer feeds; resolve failed sources without bypassing access policy; prove canonical identity and freshness. |
| B1-B6 matching | Expand requirement extraction and independent labelled judgments; measure precision, recall and false eligibility conflicts against a held-out set. |
| C1-C4 profiles | Validate inconsistent academic combinations, scanned PDF handling and revision/data lifecycle. |
| D1-D6 workspace | Verify new screens in desktop/mobile browser and accessibility, complete private saved-job integration and navigation states. |
| E1-E4 alerts | Actual 72-hour soak, notification revision lifecycle and calendar timing. |
| F1-F4 applications | PDF export, version comparison, additional evidence-based screening and application history. |
| G1-G4 integrations | Live test Gmail OAuth using authorized test account; Haveloc only with supported access and placement-office approval. |
| H1-H5 coach | Expand reviewed resource coverage and actual student evidence feedback; evaluate local generation and learning progression. |
| I1-I8 operations | Version control setup, full local privacy and concurrency review, telemetry-free performance measurement, restore drill, PostgreSQL, hosted security and consented pilot. |
| J1-J4 commercial | Measure value/cost, confirm source and provider permissions, choose payment provider and test billing before launch. |

## Optional scanned résumé support

Install the OCR Python packages with `python -m pip install -r requirements-ocr.txt`.
Install Tesseract with English language data. Put it on PATH or set `CAREER_TESSERACT`
to its absolute executable path. PDFs with readable text continue to use layout extraction.
OCR runs locally on pages with little text, within the existing upload size, page and request limits.
Check the extracted text and academic dates before confirming the profile.

## SQLite backup and recovery drill

Stop the web app and collection worker first to keep the three stores consistent.
Create a backup in a new directory on a private volume with
`python -m pilot.pilot_backup . PATH_TO_NEW_BACKUP`.
Rehearse recovery with `python -m pilot.pilot_backup PATH_TO_NEW_BACKUP PATH_TO_NEW_REHEARSAL`.
The helper uses SQLite's backup API and runs an integrity check on each copy.
The output includes any existing catalogue and search stores plus the required profile store.
For real recovery, keep the old stores separately and move the verified copies into the stopped pilot's data directory.
Before resuming writes, sign in and check a profile, saved opportunity, and application.
Backups contain private data. Restrict directory access and exclude the directory from Git.

## Private PostgreSQL migration rehearsal

Use an empty disposable database and a verified copy of the SQLite backup.
Set `DATABASE_URL`, run `alembic upgrade head`, then run
`python -m api.snapshot migrate PATH_TO_BACKUP/profiles.sqlite --dry-run`.
Compare row counts and checksums. The dry run rolls back. Remove --dry-run only after validating the destination and protecting a verified backup.
The snapshot retains accounts and durable student records. It omits session secrets, Gmail credentials,
and derived vectors. Review temporary import previews before migration. Reconnect Gmail and regenerate vectors after cutover.
The Flask application continues to use SQLite while native PostgreSQL workflows are implemented.

