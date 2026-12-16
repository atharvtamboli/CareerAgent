"""Latest ingested boards only, ranked by explicit India and remote labels."""

import os
import psycopg

with psycopg.connect(os.environ["DATABASE_URL"].replace("+asyncpg", "")) as db:
    print("# Local coverage snapshot\n")
    print(
        "Ranked by India first, then remote. Counts can overlap. Unknown names use the board slug for identification.\n"
    )
    print("## Ingestion by platform\n")
    print(
        "|Platform|Approved boards|Ingested boards|Active jobs|India|Remote|\n|---|---:|---:|---:|---:|---:|"
    )
    for row in db.execute("""WITH counts AS (
        SELECT source_id,count(*) AS jobs FROM catalogue_jobs WHERE active GROUP BY source_id)
        SELECT platform,count(*),count(c.source_id),sum(c.jobs),sum(h.india),sum(h.remote)
        FROM sources s JOIN source_health h ON h.source_id=s.id
        LEFT JOIN counts c ON c.source_id=s.id WHERE status='approved'
        GROUP BY platform ORDER BY platform"""):
        print("", *row, "", sep="|")
    print("\n## Top 50 named employers\n")
    print(
        "Names are grouped by case and whitespace. Unknown employers appear only in the board ranking.\n"
    )
    print("|Rank|Employer|Boards|Jobs|India|Remote|\n|---:|---|---:|---:|---:|---:|")
    for n, row in enumerate(
        db.execute("""SELECT min(trim(company)),count(*),sum(job_count),sum(india),sum(remote)
        FROM sources JOIN source_health ON source_id=id
        WHERE status='approved' AND name_verified IS TRUE AND nullif(trim(company),'') IS NOT NULL AND lower(trim(company))<>'unknown'
        GROUP BY lower(trim(company)) ORDER BY sum(india) DESC,sum(remote) DESC,1 LIMIT 50"""),
        1,
    ):
        print("", n, *row, "", sep="|")
    print("\n## Top 50 boards\n")
    print("|Rank|Board|Employer|Jobs|India|Remote|\n|---:|---|---|---:|---:|---:|")
    for n, row in enumerate(
        db.execute("""SELECT platform||'/'||slug,CASE WHEN name_verified THEN trim(company) ELSE 'Name unverified' END,job_count,india,remote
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
