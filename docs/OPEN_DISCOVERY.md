# Open discovery: first integration slice

Goal: remove mandatory commercial search API keys from job discovery, not remove
all HTTP interfaces. Keep the existing application, eligibility engine, MiniLM
and PostgreSQL worker. No new LLMs in this phase.

This branch adds an operator-only SearXNG JSON adapter and an importer for the
mherzog4/job-boards boards.json format. Both produce review candidates, not
live jobs. They do not modify the catalogue or approve sources automatically.

## Run

With existing API dependencies installed, run:

    python -m ops.open_discovery boards /path/to/boards.json --limit 100

Generate the registry with a reviewed/pinned upstream job-boards checkout.
Review its license, collection terms and traffic requirements first. Do not
import restricted datasets or run unbounded scans.

For a separately self-hosted SearXNG service, enable JSON search format, select
permitted engines, set CAREER_SEARXNG_URL and CAREER_DISCOVERY_DOMAINS (comma
separated reviewed domains), then run:

    python -m ops.open_discovery search "AI Intern India"

Only send generic queries (never resumes, tokens or user identifiers).
Output requires human source review. No arbitrary result page is fetched.
Do not point this at a public instance without permission.

Offline tests: python -m unittest discover -s tests -p test_open_discovery.py

## Next integration gates

1. Review upstream revisions and source terms; maintain a source approval ledger.
2. Integrate approved board candidates with existing ATS registry and bounded
   worker. Add source identifiers, provenance and cross-source deduplication.
3. Use Scrapy and Trafilatura for approved employer pages, prefer JobPosting
   structured data; stop on access denial. No CAPTCHA or login bypass.
4. Use SearXNG discovery to queue candidates, not to claim verified vacancies.
   Evaluate JobSpy per adapter only with permission; no restricted scraping.
5. Study Freehire, Job Board Aggregator and JobAggregator for architecture;
   do not copy restricted datasets or replace the existing stack wholesale.
6. Build PostgreSQL-backed search sessions and UI, freshness and outage status.
7. Benchmark real AI intern searches against manual searches, then tune MiniLM
   with cached embeddings and hybrid ranking. Larger LLMs remain deferred.

References:
- https://github.com/mherzog4/job-boards
- https://docs.searxng.org/dev/search_api.html
- https://github.com/speedyapply/JobSpy
- https://github.com/Riley-Dorrington/job-board-aggregator
- https://github.com/strelov1/freehire
- https://github.com/SammyUrfen/JobAggregator
- https://github.com/scrapy/scrapy
- https://github.com/adbar/trafilatura

No live source, database migration, deployment or end-to-end integration has
been validated by this initial slice. Existing main is unaffected.

## Shared PostgreSQL refresh

Use the existing DATABASE_URL (postgresql+asyncpg) and run python -m alembic upgrade head.
Check out https://github.com/mherzog4/job-boards at da7885cff552c513319318f2f31ed23f049f426e
and run python -m ops.registry PATH/boards.seed.json. Only the audited checksum is accepted.
The seed is MIT licensed (see job-boards-LICENSE.txt). It contains 60 boards.
Run python -m worker.review 60 to validate pending boards, then python -m worker.catalogue 10
to refresh up to ten due approved boards. Repeat until caught up. Each successful scan is due
again after six hours. Failures retry on later runs with exponential backoff. One advisory lock
serializes the CLI. Set the repository secret DATABASE_URL to enable hourly refresh against
the same migrated database. The workflow does not seed or migrate a hosted database.
Use python -m ops.registry for counts. India requires the word India in location. Remote
includes explicit remote flags and location labels. Counts overlap and do not imply eligibility.
Unknown employers remain Unknown. Other discovery links stay in manual review.

## Access policy

Only exact JSON templates in ATS_ENDPOINTS use the public API exemption.
See https://developers.ashbyhq.com/docs/public-job-posting-api,
https://developers.greenhouse.io/job-board.html and https://github.com/lever/postings-api.
No exemption for career pages. For HTML, RFC 9309 section 2.3.1.3 permits crawling on
unavailable robots (4xx). We allow 404 only, defer 429 and deny other errors including
401/403 and 5xx. No redirects or authentication retries. Never infer permission from a slug.
