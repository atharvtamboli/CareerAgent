# Merge handoff

- CI and Pages triage: release and production checks passed on the merge commit. Pages rerun found duplicate artifacts; main now names the artifact by run attempt on both upload and deploy. Deployment verification is pending.
- PostgreSQL rehearsal: Release checks passed upgrade, downgrade, re-upgrade, concurrent notification claiming and two-account watchlist and alert isolation on PostgreSQL 16.
- Optional phone companion: removed remote execution and replaced it with a direct ntfy request that sends only the count. Live delivery was not tested.
