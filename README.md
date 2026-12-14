# CareerAgent × JobBloom

Find real student openings, check eligibility and build applications you control. Your pixel explorer walks you from résumé review to a shortlist, a skill inventory and a practice plan.

[Interactive demo](https://atharvtamboli.github.io/CareerAgent/) · [Feature parity](docs/FEATURE_PARITY.md) · [Migration notes](docs/MIGRATION_NOTES.md) · [Deployment status](https://github.com/atharvtamboli/CareerAgent/actions/workflows/pages.yml)

## Try the journey

Choose **Explore demo** to walk through the crossing, inspect sample roles, bookmark one and change your study budget. The static preview uses synthetic student and match data. Its employer directory links to real careers pages. Sign-in, uploads and live alerts run only in the full app.

### From résumé to a shortlist

![Original JobBloom résumé walkthrough with a fictional student](docs/resume-demo.gif)

The GIFs show the original [JobBloom](https://github.com/AmanKumarChouhan/jobbloom) experience. In the integrated app, sign in first and confirm your details before matching. Check the eligibility review card and excluded roles before relying on a recommendation.

### Find new openings

![Original JobBloom employer and job alerts walkthrough](docs/jobbloom-demo.gif)

Search by employer, role, city or posting window. Undated jobs are available under **All**. Check the employer page before applying. LinkedIn links help find people and alumni. CareerAgent never submits an application.

## Start the full app

From the repository root, run this command with Docker Compose v2 to start Flask, FastAPI, the worker, Next.js and PostgreSQL.

~~~sh
docker compose up --build -d
~~~

Open [CareerAgent](http://127.0.0.1:3100) and check [API readiness](http://127.0.0.1:8000/readyz). The migration job should exit successfully. The worker needs internet access and may take several minutes. Check its status with **docker compose logs worker**. Stop with **docker compose down**. Database volumes persist. Open the [legacy Flask workspace](http://127.0.0.1:5050) for its separate SQLite account and screens.

1. Open **Account** and register with an email and a password of at least 12 characters.
2. Return to **Journey**. Choose a PDF and select **Find real jobs**. Use **Profile** instead for DOCX or TXT. Correct the suggestions and confirm. The server retains extracted evidence for review. Never upload a résumé to the static demo.
3. Check **Matches**, bookmark roles and explore skill suggestions. Open **Application kit** to review the listing, build practice tasks and prepare a draft. Save a reviewed version before downloading DOCX.
4. Use **Applications** for status updates, **Agenda** for ICS, **Inbox** for campus notices and **Privacy** for password-confirmed export or deletion.

## Configure the pilot

Use [.env.example](.env.example) as a reference. Keep secrets outside Git. Normal startup requests Cloudflare, Palantir and Razorpay. Set CAREER_APPROVED_SOURCES to an empty value to disable polling or supply a comma-separated list of reviewed registry names. A directory listing does not imply an active feed. Keep CAREER_FIXTURES at 0. Use 1 only in a separate disposable development stack.

| Component | Address and scope |
|---|---|
| Next.js | 127.0.0.1 port 3100. Browser requests use the same-origin /rest proxy |
| FastAPI | 127.0.0.1 port 8000. [API docs](http://127.0.0.1:8000/docs) |
| Worker | No inbound port. Publishes jobs, matches and deadline alerts to PostgreSQL |
| Flask | 127.0.0.1 port 5050. Legacy SQLite pilot, separate accounts and session |
| PostgreSQL | Internal port 5432. Alembic upgrades on startup |

The SQLite pilot remains available separately with Python 3.11, the API requirements, **python -m pilot.career**, **python -m pilot.profile_app** and **python -m pilot.phase4 --watch** (from the repository root). Keep pilot identities separate from PostgreSQL. See [operations](docs/OPERATIONS.md) and [pilot options](docs/PILOT_SETUP.md) for provider setup. Older docs describe the pre-merge frontend.

Optional providers include Google login, Gmail, Tavily, Brave, MiniLM, Ollama and sandbox billing. Web discovery remains in the legacy pilot. The hosted API uses PostgreSQL text ranking and optional local embeddings. Without an installed model, deterministic ranking still runs. CAREER_OPERATOR_IDS restricts source administration. Do not expose this development stack publicly.

### Notifications

Save a watchlist and opt into 30-minute checks. Grant desktop permission only if wanted. The worker runs independently. For optional ntfy delivery, run **python -m ops.job_alert** as an ordinary user on the API host with CAREER_NTFY_TOPIC (a private random topic with 24–64 URL-safe characters) and CAREER_ALERT_SESSION (a current local session) supplied through a secure process environment. Never share or commit session values. Use an ordinary user scheduler every 30 minutes and renew expired sign-ins. The helper verifies a pinned upstream script and invokes only its ntfy function. The notification contains a count. Delivery is at most once across desktop and phone. A delivery failure leaves the in-app record available.

## Verify a change

Use Python 3.11 and Node 22. In a clean virtual environment run

~~~sh
python -m pip install -r requirements-test.txt
python -m pip check
python -m pytest -q tests/bloom
python -m unittest discover -s tests -p "*.py"
cd frontend
npm ci
npm run lint
npm run typecheck
npm run build
npm audit
npx playwright install chromium
npm test
~~~

For the PostgreSQL rehearsal, set CAREER_TEST_DATABASE_URL to an **empty disposable** postgresql+asyncpg database. The browser suite expects a separate fixture stack at TEST_ORIGIN with CAREER_FIXTURES=1 and polling disabled. Never run those checks against student data. Build the Pages artifact with **node pages.mjs** from frontend. Serve its .pages/out directory under /CareerAgent/.

[Privacy draft](docs/PRIVACY.md) · [Terms draft](docs/TERMS.md) · [License notice](LICENSE)
