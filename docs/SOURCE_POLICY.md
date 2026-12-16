# Source policy

Use applicable public ATS JSON endpoints, manually reviewed official links, the pinned MIT board seed and Common Crawl URL identifiers. Public availability alone does not grant redistribution rights. Keep review evidence, respect provider terms and rate controls, and retain the original apply link. For HTML candidates, review terms and robots instructions before any fetch. The [discovery notes](OPEN_DISCOVERY.md) identify the fixed endpoints and review procedure.

Internshala, Naukri, LinkedIn and Wellfound have no permitted feed in CareerAgent and are excluded from ingestion and scraping. A link-out is separate from collecting data. Optional search services receive generic queries only. Keep unverified employer names visibly labelled.

## Private data

The public Pages demo uses fictional data. Local private flows can process résumé files, profile evidence, application drafts and account data. The Flask pilot stores private data in SQLite. The local FastAPI workspace uses a separate PostgreSQL account and storage boundary. Keep uploads, database files, tokens, secrets and models out of Git. Keep optional Gmail, Google login, OCR, local AI and other integrations disabled unless intentionally configured. Use synthetic inputs for public demonstrations.

The Flask résumé path caps files at 2 MiB and requests at 2 MiB plus 64 KiB. The authenticated FastAPI résumé path has the same caps. The separate local extraction demo caps files at 5 MiB plus 64 KiB of multipart overhead at its parser. The application private response paths set `Cache-Control: no-store` and the local backends do not advertise wildcard CORS. The public Pages host serves static demo assets under its own hosting policy.
