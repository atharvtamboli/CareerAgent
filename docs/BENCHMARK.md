# Live catalogue evaluation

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

## Owner review

1. In [dedup_review.csv](eval/dedup_review.csv), enter y only for the same vacancy, n for
different vacancies. Compare both URLs, employer, title, location and posting identifiers.
Leave uncertain pairs blank. Only labelled merged rows contribute to precision. Near-neighbours
can reveal missed duplicates but do not provide a population recall estimate.
2. In [relevance_review.csv](eval/relevance_review.csv), enter y or n for each result against
its query. Preserve row order. Only fully labelled groups of 20 contribute to the macro average.
3. Run python -m ops.live_eval score. Run python -m ops.live_eval export only to sample a new
catalogue. It refuses to overwrite labelled sheets. Sampling is deterministic and the queries
are manually selected. Generalization to user traffic was not measured.

## Link check

Run python -m ops.link_integrity on the migrated local catalogue. The [sample](eval/link_summary.json)
used 200 distinct official apply or fallback listing URLs on five ATS hosts while recovery was
running. The check respected robots rules, used HEAD and allowed a limited GET only for
unsupported HEAD. Redirect targets were not followed. A successful response does not establish
that applications are still accepted. Two dead responses at least 24 hours apart can mark
a link dead. Only a complete source refresh can close a missing vacancy.

The 40 synthetic queries and synthetic pair cases are regression tests. They provide no
live accuracy estimate. No ranker comparison, hosted latency or employer-wide coverage rate
was measured.
