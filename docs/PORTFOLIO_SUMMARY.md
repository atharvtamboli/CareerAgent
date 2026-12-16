# CareerAgent portfolio summary

## Project description

CareerAgent is a local portfolio project for exploring public job openings and organizing application work. A Next.js interface connects to a FastAPI workspace, with a Python worker and PostgreSQL behind the shared catalogue. The original Flask pilot keeps private workflows in a separate SQLite store. CareerAgent reviews public applicant tracking system boards before ingestion, preserves original employer links, normalizes explicit locations, and groups likely duplicate listings. A recorded local run captured 24,077 active source listings from 391 approved boards, including 497 India-labelled rows. The registry marks 298 boards with unverified employer names. A link sample recorded 136 direct successes and 64 redirects without following destinations. Synthetic regression fixtures cover known behaviours, while independent precision and recall await owner labels. The public GitHub Pages walkthrough uses fictional profiles and matches. The full application runs locally. The project is frozen for portfolio review, with its redistribution licence and written JobBloom permission pending.

## Résumé bullets

- Integrated a Next.js frontend with a FastAPI workspace and legacy Flask pilot. Verified all four application processes, including the worker, in a clean-clone local smoke test with PostgreSQL.
- Built a public ATS ingestion pipeline that recorded 24,077 active source listings across 391 approved boards in one local snapshot.
- Implemented explicit location and employer verification labels. The recorded snapshot identified 497 India-labelled source listings and flagged 298 boards with unverified employer names.
- Built a link-integrity checker. In the recorded 200-link run it classified 136 direct successes and 64 redirects without following redirect targets.
- Prepared label-ready evaluation sets with 100 merged pairs, 100 unmerged near-neighbours and 400 returned results across 20 search queries.
- Maintained automated coverage for the local résumé, security and boundary paths, with 32 tests and 10 subtests passing in the portfolio verification run.

## 90-second demo script

| Time | On screen | Say |
| --- | --- | --- |
| 0:00–0:15 | Open the Pages demo and point out the demo label. | CareerAgent is a portfolio project that brings public employer postings into a searchable catalogue. This public walkthrough uses a fictional student profile and example matches. It runs without uploading a résumé. |
| 0:15–0:32 | Select **Explore demo** and open the first match's **Details**. | The dashboard shows why a role was suggested, what skills are already present, and what needs confirmation. These are example results. In the local app, the profile and workspace sit behind separate private services. |
| 0:32–0:47 | Open **Employers** and try a search. | This is the directory view. Actual ingestion is separate. The worker reviews public ATS boards, keeps original employer links, and marks board names it cannot verify. The search index groups likely duplicates. |
| 0:47–1:12 | Show the README architecture and the limitations. | Next.js is the frontend, FastAPI and PostgreSQL support the workspace and catalogue, and the original Flask pilot uses SQLite. The recorded local snapshot contains 24,077 source rows and 497 India labels. About three quarters of the approved boards have unverified employer names. |
| 1:12–1:30 | Open the evaluation notes and return to the demo. | I recorded direct HTTP responses and redirects separately and exported review sets for independent labels. Precision and recall are still open. This is a frozen portfolio project. The static demo is public and the full app runs locally. |

## Release notes for v0.1-portfolio

### Changelog

- Consolidated the technical and project documentation and recorded local and CI verification.
- Added third-party attribution, documented the audit scope and preserved the owner-labelling workflow.
- Replaced the old walkthrough GIFs with screenshots from the current synthetic demo.

### Limitations

- The recorded local snapshot had 497 India-labelled source rows of 24,077. The ATS catalogue is skewed toward overseas roles. Internshala, Naukri, LinkedIn and Wellfound were excluded from data collection.
- The registry marked 298 of 391 approved boards as having unverified employer names. Independent accuracy, precision and recall remain unmeasured. Synthetic fixtures are regression evidence.
- The recorded 200-link sample had 136 direct 2xx and 64 unfollowed redirects. The sample does not establish current vacancy status.
- Only the synthetic demo is hosted. The Flask pilot stores private data locally in SQLite. Hosted private flows, Google/Gmail login and OCR remain unverified.
- Frozen portfolio project. Commercial use and redistribution rights have not been established. The project licence and written JobBloom permission are pending.
