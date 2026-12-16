"""Latest ingested boards only, ranked by explicit India and remote labels."""

import os
import psycopg

with psycopg.connect(os.environ["DATABASE_URL"].replace("+asyncpg", "")) as db:
    print("# Local coverage snapshot\n")
    print(
        "Ranked by India first, then remote. Counts can overlap. Unknown names use the board slug for identification.\n"
    )
    print("|Rank|Board|Employer|Jobs|India|Remote|\n|---:|---|---|---:|---:|---:|")
    for n, row in enumerate(
        db.execute("""SELECT platform||'/'||slug,coalesce(trim(company),'Unknown'),job_count,india,remote
    FROM sources JOIN source_health h ON source_id=id WHERE status='approved' AND EXISTS
    (SELECT 1 FROM catalogue_jobs j WHERE j.source_id=sources.id AND active)
    ORDER BY india DESC,remote DESC,slug LIMIT 50"""),
        1,
    ):
        print("", n, *row, "", sep="|")
    print("\n## Review outcomes\n")
    for row in db.execute("""SELECT platform,status,coalesce(error,'-'),count(*) FROM sources LEFT JOIN source_health h
    ON source_id=id GROUP BY 1,2,3 ORDER BY 1,2,3"""):
        print("-", *row)
