# Architecture

- **Next.js** renders the pixel UI and proxies workspace requests to FastAPI. The Pages build exports a separate static demo with synthetic data.
- **FastAPI** owns the shared job catalogue, workspace API and its PostgreSQL records. Alembic owns database revisions. The generated client types live in `frontend/lib/api.d.ts`.
- **Flask pilot** provides the original account and private workflows with its own SQLite files. Its accounts and data are separate from the PostgreSQL workspace.
- **Python worker** handles catalogue refresh and queued work. An incomplete source refresh preserves previously cached jobs. Deduplication preserves original source links.

The [README](../README.md) contains the local startup command. Compose binds the API, web and pilot to loopback and waits for migrations before starting the Python services. Its default worker can contact configured public boards. Set `CAREER_APPROVED_SOURCES` to an empty value in a local `.env` for an isolated run. Copy options from the repository's single `.env.example` only as needed. Fixtures are opt-in via `CAREER_FIXTURES=1`.

The worker and workspace use PostgreSQL; stop the Flask pilot before copying its SQLite files. Backups and disposable rehearsal databases belong outside Git. See [feature parity](FEATURE_PARITY.md) for workflows and [source policy](SOURCE_POLICY.md) for data boundaries.
