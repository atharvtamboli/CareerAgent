"""Import the audited boards.seed.json (also accepted as boards.json)."""

import hashlib
import json
import os
import sys
from pathlib import Path

import psycopg
from core.open_discovery import board_candidates

REV = "da7885cff552c513319318f2f31ed23f049f426e"
DIGEST = "f14277085c6a26302ed448802161bf5725312debcefdea42d77af101ad3fbd7c"


def seed(db, path):
    data = Path(path).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Unreviewed registry revision")
    for item in board_candidates(json.loads(data)):
        db.execute(
            """INSERT INTO sources(platform,slug,policy,upstream_rev)
        VALUES(%s,%s,'mherzog4/job-boards MIT; public posting API only',%s)
        ON CONFLICT DO NOTHING""",
            (item.source, item.title, REV),
        )


def report(db):
    for row in db.execute("""SELECT platform,status,count(*) boards,
        sum(job_count) jobs,sum(india) india,sum(remote) remote
        FROM sources LEFT JOIN source_health ON source_id=id
        GROUP BY platform,status ORDER BY platform,status"""):
        print(row)


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"].replace("+asyncpg", "")) as db:
        if len(sys.argv) > 1:
            seed(db, sys.argv[1])
        report(db)
