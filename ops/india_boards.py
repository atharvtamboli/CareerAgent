"""Try a reviewed employer name on a bounded set of documented public boards."""

from pathlib import Path
import re
import os
import psycopg
from ops.expand import add


def seed(db):
    for name in Path("ops/india.txt").read_text().splitlines():
        slug = re.sub("[^A-Za-z0-9]", "", name)
        if not slug:
            continue
        for platform, value in (
            ("greenhouse", slug.lower()),
            ("smartrecruiters", slug),
        ):
            add(db, platform, value, "India:" + name, "india-v1")


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"].replace("+asyncpg", "")) as db:
        seed(db)
