# Open discovery

## Local catalogue on 17 December 2026

391 approved boards supplied 24,077 active source listings before clustering. Of these listings,
497 had an explicit India label and 9,157 were remote-labelled. These groups overlap.
The 93 named boards represent 92 distinct normalized names. The other 298 boards expose a
slug labelled name unverified in search and detail. See the evaluation and platform totals below.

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

## Shared PostgreSQL refresh

Use the existing DATABASE_URL (postgresql+asyncpg) and run python -m alembic upgrade head.
Check out https://github.com/mherzog4/job-boards at da7885cff552c513319318f2f31ed23f049f426e
and run python -m ops.registry PATH/boards.seed.json. Only the audited checksum is accepted.
The seed is MIT licensed (see job-boards-LICENSE.txt). It contains 60 boards.
Run python -m worker.review 60 to validate pending boards, then python -m worker.catalogue 10
to refresh up to ten due approved boards. Repeat until caught up. Each successful scan is due
again after six hours. Failures retry on later runs with exponential backoff. One advisory lock
serializes the CLI. The optional scheduled workflow requires a migrated database. This snapshot was collected locally.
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


## Snapshot by platform

Ranked by India first, then remote. Counts can overlap. Unknown names use the board slug for identification.

## Ingestion by platform

|Platform|Approved boards|Ingested boards|Active jobs|India|Remote|
|---|---:|---:|---:|---:|---:|
|ashby|295|295|11749|79|7082|
|greenhouse|90|90|11643|258|2043|
|lever|3|3|436|0|8|
|smartrecruiters|3|3|249|160|24|


## Live catalogue evaluation

Local snapshot, 17 December 2026. Source rows can repeat a vacancy across boards.
536 boards were reviewed, with 391 approved and 145 rejected. There were 24,077 active
listings, including 497 India-labelled and 9,157 remote-labelled rows. An explicit single
country normalized to India on 494 rows. No eligibility inference was made.

| Measure | Live sample | Result |
|---|---|---|
| Merge precision | 100 merged groups selected from 645, plus 100 unmerged near-neighbours | Not measured, awaiting labels |
| Search precision@20 | 20 queries with 20 returned results each | Not measured, awaiting labels |
| Direct HTTP success | 136 of 200 | 68% |
| HTTP redirect | 64 of 200 | 32% |
| HTTP 404 or 410 | 0 of 200 | 0% |
| Inconclusive link | 0 of 200 | 0% |

### Owner review

1. In [dedup_review.csv](eval/dedup_review.csv), enter y only for the same vacancy, n for
different vacancies. Compare both URLs, employer, title, location and posting identifiers.
Leave uncertain pairs blank. Only labelled merged rows contribute to precision. Near-neighbours
can reveal missed duplicates but do not provide a population recall estimate.
2. In [relevance_review.csv](eval/relevance_review.csv), enter y or n for each result against
its query. Preserve row order. Only fully labelled groups of 20 contribute to the macro average.
3. Run python -m ops.live_eval score. Run python -m ops.live_eval export only to sample a new
catalogue. It refuses to overwrite labelled sheets. Sampling is deterministic and the queries
are manually selected. Generalization to user traffic was not measured.

### Link check

Run python -m ops.link_integrity on the migrated local catalogue. The [sample](eval/link_summary.json)
used 200 distinct official apply or fallback listing URLs on five ATS hosts while recovery was
running. The check respected robots rules, used HEAD and allowed a limited GET only for
unsupported HEAD. Redirect targets were not followed. A successful response does not establish
that applications are still accepted. Two dead responses at least 24 hours apart can mark
a link dead. Only a complete source refresh can close a missing vacancy.

The 40 synthetic queries and synthetic pair cases are regression tests. They provide no
live accuracy estimate. No ranker comparison, hosted latency or employer-wide coverage rate
was measured.
