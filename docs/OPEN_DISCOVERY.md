# Open discovery

## Local catalogue on 17 December 2026

391 approved boards supplied 24,077 active source listings before clustering. Of these listings,
497 had an explicit India label and 9,157 were remote-labelled. These groups overlap.
The 93 named boards represent 92 distinct normalized names. The other 298 boards expose a
slug labelled name unverified in search and detail. See [coverage](COVERAGE.md),
[initial name audit](NAME_AUDIT.md) and [evaluation](BENCHMARK.md).

The original seed approval path did not require an official employer name. The database now
requires an explicit name verification decision. A valid nonempty public feed without a name
can be approved with name_verified=false. The 268 Ashby boards rerun with
python -m ops.recover_names all passed under this rule, adding 9,887 listings.
The UI keeps stable original keys for previously saved jobs. Never use a slug as an official name.

The optional SearXNG adapter only supplies review candidates. Keep it off unless configured.
Never submit profile data or documents to search providers.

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

## Scope

Discovery is limited to public APIs, pinned seed inputs and Common Crawl URL identifiers.
No restricted JobSpy adapters or scraped HTML sources are enabled. The 12 prefix retries
across CC-MAIN-2026-47 and CC-MAIN-2026-43 returned HTTP 504. No new identifiers were
recovered. Run python -m ops.cdx_retry to resume. Successful slices are cached locally.
Review any new slug file before committing. No crawled content belongs in the repository.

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

Only the fixed JSON board endpoints in core/open_discovery.py, worker/boards.py and worker/public_ats.py use the public API exemption.
See https://developers.ashbyhq.com/docs/public-job-posting-api,
https://developers.greenhouse.io/job-board.html and https://github.com/lever/postings-api.
Workable documents the [public accounts API](https://help.workable.com/hc/en-us/articles/115012771647-Using-the-Workable-API-to-create-a-careers-page).
The adapter directly requests the fixed apply.workable.com widget endpoint identified by
that API. [SmartRecruiters public postings](https://developers.smartrecruiters.com/reference/v1listpostings)
are restricted to PUBLIC and must paginate to a consistent total. Incomplete scans preserve cached jobs.
No exemption for career pages. For HTML, RFC 9309 section 2.3.1.3 permits crawling on
unavailable robots (4xx). We allow 404 only, defer 429 and deny other errors including
401/403 and 5xx. No redirects or authentication retries. Never infer permission from a slug.

## Owner setup for a hosted database

1. In Neon create a Free project, select the database and role under Connect, disable pooling and copy the direct PostgreSQL URI. Keep TLS required. Never paste credentials into chat, git, logs or a workflow file.
2. On GitHub open Settings > Secrets and variables > Actions > New repository secret. Save the direct postgresql:// URI as DATABASE_URL. Use the same database for FastAPI.
3. From a clean checkout of main with Python 3.12 and a virtual environment, run the following in PowerShell. Enter the same direct URI at the hidden prompt. The migration uses asyncpg and the worker uses psycopg.

```powershell
python -m pip install -r api/requirements.txt
$uri = Read-Host 'Direct Neon URI' -AsSecureString
$env:DATABASE_URL = [Net.NetworkCredential]::new('', $uri).Password
$direct = $env:DATABASE_URL
$env:DATABASE_URL = ($direct.Split('?')[0] -replace '^postgresql://','postgresql+asyncpg://') + '?ssl=require'
python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
$env:DATABASE_URL = $direct
git clone https://github.com/mherzog4/job-boards ../boards
git -C ../boards checkout da7885cff552c513319318f2f31ed23f049f426e
python -m ops.registry ../boards/boards.seed.json
python -m ops.india_boards
python -m ops.expand
python -m worker.review 60
python -m ops.registry
Remove-Item Env:DATABASE_URL
Remove-Variable direct,uri
```

4. Repeat review before clearing the environment for any remaining pending batches. Curated names require an exact case-insensitive match. Local approvals are not copied.
5. Open Actions > Refresh public boards > Run workflow > main. Check the counts and logs. Each hourly run permits 10 boards, 10 API requests, 300 worker seconds and eight minutes including setup. Missing configuration fails explicitly.
6. The first day of each month at 12 UTC a successful scheduled run attempts a heartbeat commit on automation/catalogue-heartbeat. This needs repository write permission for that job only. Check Actions monthly for missed schedules or disabled workflows. No protected settings are changed.
7. Each refreshed description is capped at 8 KiB. Monitor Neon storage including indexes and closed rows. A per-row cap cannot guarantee a fixed total size. Pause expansion before hitting the free quota.

## Slug expansion and verification

Run python -m ops.cdx for at most one index page per configured host in CC-MAIN-2026-47.
The cache .cdx-CC-MAIN-2026-47.json contains only slugs and is ignored by git.
See https://commoncrawl.org/terms-of-use and https://index.commoncrawl.org/.
The committed ops/slugs.json contains only URL identifiers. No crawled page content is retained.
A 504 is an unavailable page, never evidence of an empty host. The curated list is ops/india.txt.
Run python -m ops.expand, then python -m worker.review 60 in separate batches.
Each successful new review ingests its validated response. Rejected records require operator
review before resetting status. Run python -m ops.coverage_report for fresh local rankings.

The 44-name India list is company names only. Run python -m ops.india_boards to try Greenhouse
and SmartRecruiters identifiers. Existing registry entries are preserved. Five matched boards
supplied 325 jobs, including 172 India-labelled and 24 remote-labelled listings.
Location normalization recognizes only explicit names in the source label. City and country
are independent. Multi-country strings can match India search with country left unknown.
City aliases such as Bangalore and Bengaluru normalize to Bengaluru. Coverage is limited by
the place vocabulary. The raw label remains available.

Ten sources per hourly run cannot refresh this entire catalogue every six hours. Six hours
is the earliest retry after a successful scan. Hosted freshness and storage were not measured.
