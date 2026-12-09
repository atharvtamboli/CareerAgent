# CareerAgent

**An evidence-driven career assistant for students and early-career professionals.**

CareerAgent helps students discover real employer opportunities, understand their eligibility, prepare applications and manage their learning journey from a single workspace. The current release is a local-first MVP, designed for a student pilot before public deployment.

## Why CareerAgent?

Students often miss relevant opportunities because listings are spread across employer sites, placement notices and email. Generic recommendations can surface jobs that require a different graduation year, discipline or experience level. CareerAgent combines verified employer feeds, explicit eligibility rules and semantic matching to make discovery more relevant and explainable.

## Architecture

```mermaid
flowchart TD
    A[Employer ATS feeds] --> B[Collection worker]
    B --> C[Public job index]
    D[Resume upload] --> E[Extract and confirm profile]
    C --> F[Eligibility + hybrid retrieval]
    E --> F
    F --> G[Student workspace]
    H[Private campus and email notices] --> G
    G --> I[Applications and tracker]
    G --> J[Alerts and calendar]
    G --> K[Career coach]
    K --> L[Optional local LLM]
```

The app uses a Python/Flask modular monolith, Jinja templates, CSS and JavaScript. SQLite separates public job data from private student data. An independent worker refreshes sources, indexes cached embeddings and generates alerts. The future hosted version targets PostgreSQL and a persistent worker.

### AI and retrieval

- MiniLM (sentence-transformers) produces local embeddings for semantic job matching. SQLite FTS5 and role aliases complement vector retrieval.
- Explicit academic, location and experience rules separate recommendations, cases requiring review and known conflicts.
- The optional Ollama coach generates practice suggestions using selected posting and confirmed profile evidence. It is disabled by default and requires a local model and consent.
- Applications use deterministic evidence-based drafts. No automatic applications, invented qualifications or guaranteed hiring scores.
- The planned resume extraction redesign adds layout-aware PDF parsing, OCR fallback and schema-validated local LLM extraction. This is not yet implemented; the current parser handles text PDF, DOCX and TXT with manual confirmation.

## Implemented features

| Module | Current functionality |
| --- | --- |
| Discovery | Greenhouse, Lever and Ashby employer boards; source health, snapshot history, bounded refresh tasks and optional budgeted web discovery |
| Resume lab | Resume extraction, editable fields, confirmed profile revisions, evidence and academic details |
| Matching | Local embeddings, full-text retrieval, role aliases, eligibility and review buckets, employer links |
| Dashboard | Personalized opportunities, saved/dismissed roles, in-app alerts and deadlines |
| Applications | Editable resume/cover letter/answer evidence, review-gated DOCX exports, version restoration and status tracker |
| Campus and inbox | Private CSV, pasted notices, EML import and consent; optional Gmail OAuth adapter for individually selected messages |
| Career coach | Skill evidence, practice tasks, saved learning roadmap, curated references and optional local AI |
| Calendar and privacy | Follow-up dates, ICS export, password-confirmed account export/deletion |

## Run locally

Use Python 3.11 or newer. From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python career.py
python profile_app.py
```

Open **http://127.0.0.1:5050**. Register a local account, upload and confirm your profile, and browse opportunities. An empty installation starts without a prebuilt job database; the refresh command retrieves listings from supported public employer feeds. For continuous collection and alerts, run in another terminal:

```powershell
python phase4.py --watch
```

### Optional semantic model

```powershell
python -m pip install -r requirements-embeddings.txt
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2').save('models/all-MiniLM-L6-v2')"
```

The worker indexes changed jobs and confirmed profiles. Keyword matching remains available without the model. Download model weights separately; they are excluded from the repository.

### Optional integrations

All external credentials are supplied by the operator through environment variables. No keys, OAuth secrets or personal data are included. Public ATS discovery works without a commercial search key. Tavily and Brave adapters are optional, and Gmail requires user consent and Google OAuth configuration. Local AI requires an installed Ollama model with cloud features disabled. See [pilot setup](docs/PILOT_SETUP.md) for configuration.

## Project structure

| File | Responsibility |
| --- | --- |
| `profile_app.py` | Flask entry point, accounts, resume review, opportunity views |
| `career.py`, `web_discovery.py` | Source registry, ingestion, search and posting storage |
| `matching.py`, `retrieval.py` | Eligibility, lexical and semantic retrieval |
| `resume_profile.py`, `job_description.py` | Profile extraction and concise job evidence |
| `phase4.py` | Durable background collection and notification worker |
| `applications.py`, `calendar_view.py` | Drafts, version history, tracker and calendar |
| `integrations.py`, `gmail_integration.py` | Private notice imports, optional Gmail access |
| `coach.py`, `learning_resources.py`, `ai_gateway.py` | Learning plans and optional local generation |
| `privacy.py`, `pilot_metrics.py` | Account data controls and aggregate pilot metrics |
| `templates/`, `static/` | Web interface and local assets |
| `docs/` | Architecture, execution backlog and pilot instructions |

## Roadmap to the final product

1. **Resume quality:** layout-aware extraction, character spacing repair, OCR, structured experience/skills and verified evidence.
2. **Trustworthy discovery:** broader employer coverage across disciplines, independent eligibility and ranking evaluation, canonical posting identity and freshness.
3. **Reliable daily assistant:** 72-hour worker soak, better notifications, accessibility, complete private import and application workflows.
4. **Student pilot:** live Gmail and local AI verification, consented student feedback, accuracy, performance and privacy validation.
5. **Hosted product:** PostgreSQL migration, production authentication, HTTPS, backups, monitoring and authorized institutional integrations.
6. **Commercial release:** measured product value, source and provider permissions, pricing validation and payment integration.

The intended product is a reliable, personalized career workspace that catches relevant opportunities early and helps students prepare truthful applications. Coverage is measured against monitored sources; no claim of finding every job or guaranteeing eligibility is made.

## Status and limitations

This is a working local MVP, not a production service. Existing local audits verified the core desktop/mobile workflows and targeted eligibility, privacy and integration regressions. Live Gmail consent, local LLM quality, independent ranking accuracy, long-running operation and hosted security remain open. See the [release roadmap](docs/ROADMAP.md) and [pilot setup](docs/PILOT_SETUP.md).

## Data and privacy

Runtime SQLite databases, resume contents, email imports, OAuth credentials, downloaded models and local archives are excluded from Git. Confirmed student data stays local by default. Employer listings preserve their source links; public visibility alone does not establish redistribution rights. Review provider terms before hosting a shared commercial feed.
## Staged release

## Contributor handoff (7 December 2026)

Start with the [original Phase 1 audit and nine-stage migration plan](docs/PHASE_1_AUDIT.md). It describes the original baseline; the table below records progress since that audit. The working Flask pilot remains the reference implementation until the replacement passes workflow parity.

| Stage | Current state | Remaining work |
| --- | --- | --- |
| 1. Audit and foundation | Partial: PDF dependency updated, release tests restored, access limits added | Rotate any previously exposed credential; complete dependency audits, parsing fixtures and resource limits |
| 2. Student design | Partial: student workspace and Next.js preview | Finish design system, mobile and accessibility acceptance |
| 3. Next.js and FastAPI | Scaffold implemented with public catalogue, private proxy, environment template and CI | Clean build and dependency checks; complete versioned API contracts |
| 4. PostgreSQL | Public catalogue migration and rehearsal test implemented | Migrate private profiles and search/operations stores, reconcile ownership, history and restore/rollback |
| 5. Identity and profile | Local account controls, optional Google identity linking and eligibility rules | Live OAuth verification, comprehensive two-account regression, improved PDF layout/OCR and reauthentication |
| 6. Workflow migration | Existing Flask workflows available; preview exposes matches, tracker, agenda and practice | Port remaining workflows to API contracts, verify ranking, worker and notifications |
| 7. Student and admin UI | Partial preview and restricted source controls | Full route parity, responsive and accessibility checks |
| 8. Payment sandbox | Pending | Confirm INR price and offering, integrate hosted checkout, verified webhook, entitlement, refunds and cancellation |
| 9. Staging and release | Local release suite: 10 tests passed | Independent matching evaluation, 72-hour worker soak, backup restore, staging performance, student pilot and deployment |

Development budget: zero paid spending; hosting is deferred to the owner. Use sandbox or local services only. Never commit live credentials, databases, uploaded CVs, private emails, model weights or dependency folders. The repository contains sanitized release checks for contributors; run them before submitting changes. The [pilot setup](docs/PILOT_SETUP.md) and [roadmap](docs/ROADMAP.md) contain the operating instructions and release gates.

### Preview setup

The Flask student pilot and its SQLite databases are still the primary application. A separate Next.js frontend and FastAPI public catalogue can be evaluated locally. From the repository root, install api/requirements.txt in a clean Python environment, then run:

    python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
    python -m unittest discover -s tests -p release_checks.py

In frontend/, install the package dependencies and run npm run dev. The frontend reads CAREER_API_ORIGIN on the server. Leave DATABASE_URL unset for the read-only local catalogue. For a disposable PostgreSQL staging database set DATABASE_URL to a postgresql+asyncpg connection string, run alembic upgrade head and python -m api.import_catalogue career.sqlite. Only the public jobs table is imported. Do not point this preview at an existing production database. Stop the preview processes to return to the Flask pilot.

Environment values must be supplied by the shell or deployment manager. See .env.example. CAREER_OPERATOR_IDS is a comma-separated list of trusted numeric account IDs. Public users see listing provenance. Signed-in students can suggest boards. Operators review suggestions at /sources. For HTTPS deployment the Flask pilot requires CAREER_ENV=production and a strong CAREER_SESSION_SECRET.

Release gates include isolated dependency audit, frontend lockfile and build, PostgreSQL rehearsal and private data migration, complete route parity, Google sign-in, INR checkout, browser accessibility and recovery tests. No live billing or hosted deployment is configured.
GOOGLE_LOGIN_CLIENT_ID, GOOGLE_LOGIN_CLIENT_SECRET and GOOGLE_LOGIN_CALLBACK configure the optional Google account flow in the Flask pilot. Register the exact callback in the provider console. Existing accounts link from Privacy after signing in. Google sign-in has separate consent and credentials from Gmail. Live provider verification is pending.

### Personalized opportunities in the web preview

Start the Flask pilot on port 5050, the catalogue API on port 8000 and Next.js on port 3000. Use the same browser origin (localhost:3000) throughout. Open /matches, sign in at /account, then open /profile to upload and confirm your résumé. Return to /matches to inspect recommended, needs-review and excluded employer postings. Each result links to its detailed eligibility evidence. Campus notices and the full filter set are available at /openings.

The preview proxies private routes to the Flask pilot on loopback; CAREER_PILOT_ORIGIN overrides that internal origin. Private matches reuse the pilot's confirmed profile, session, freshness rules and ranking. Public catalogue PostgreSQL support does not migrate these private records. Configure both services against the same catalogue before piloting. The manual release workflow includes a PostgreSQL rehearsal using synthetic jobs in an empty database.

On the Next.js origin, /tracker lists your applications from newest to oldest and opens the existing kit editor. /agenda lists your reminders, follow-ups, campus deadlines and outstanding learning tasks with an ICS download. Both pages use the signed-in pilot session.

In the Next.js workspace, /practice lists your job-specific learning plans with completed tasks, weekly hours and the earliest unfinished deadline. Open a plan to review employer evidence, record practice notes or update progress.


### Migration release-gate follow-up (9 December 2026)

The P0/P1 branch adds optional offline OCR for scanned résumé PDFs, broader two-account application isolation checks, a local SQLite backup and recovery command, and worker lease fencing for alert writes. See [pilot setup](docs/PILOT_SETUP.md) for OCR and recovery setup. Independent résumé and eligibility evaluation, migration of private and operational data to PostgreSQL, full FastAPI workflow parity, persistent Gmail access, and a real worker soak remain open.

The migration/release-gates branch adds automatic push and PR checks for Python, PostgreSQL and the Next.js build, npm audit, pip check, and a symmetric two-account application-list regression. These changes require successful CI before merge. The existing PDF extractor already attempts pypdf layout mode and repairs spacing; scanned-page OCR and independently evaluated structured extraction remain open. The public PostgreSQL catalogue remains a snapshot, not a replacement for private SQLite persistence or the collection worker. No live services, billing or hosting have been activated. Full FastAPI and PostgreSQL parity, native frontend workflows, provider verification, worker soak and recovery tests remain release blockers.
