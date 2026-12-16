import json, os, re
from pathlib import Path
import psycopg
from ops.cdx import INDEX, HOSTS


def add(db, platform, slug, policy, rev):
    if platform in HOSTS and re.fullmatch("[a-zA-Z0-9_-]{1,80}", slug):
        db.execute(
            """INSERT INTO sources(platform,slug,policy,upstream_rev)
        VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
            (platform, slug, policy, rev),
        )


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"].replace("+asyncpg", "")) as db:
        for name in Path("ops/india.txt").read_text().splitlines():
            add(
                db,
                "greenhouse",
                name.lower().replace(" ", ""),
                "India:" + name,
                "india-v1",
            )
        path = Path(f".cdx-{INDEX}.json")
        if not path.exists():
            path = Path("ops/slugs.json")
        if path.exists():
            for platform, slugs in json.loads(path.read_text()).items():
                for slug in slugs:
                    add(db, platform, slug, "Common Crawl URL only", INDEX)
