"""Refresh approved sources atomically. Existing alert and feedback keys stay stable."""

from worker.review import main
from core.locations import places


def save(db, src, url, rows):
    sid = src["id"]
    company = src["company"] or (rows and rows[0].get("company")) or "Unknown"
    if src.get("name_verified") is False:
        company = src["slug"] + " (name unverified)"
        if db.execute(
            "SELECT 1 FROM catalogue_jobs WHERE source_id=%s AND company='Unknown' LIMIT 1",
            (sid,),
        ).fetchone():
            company = "Unknown"
    elif company != "Unknown" and not src["company"]:
        db.execute("UPDATE sources SET company=%s WHERE id=%s", (company, sid))
    keys = []
    values = []
    for row in rows:
        key = f"{src['platform']}:{src['slug']}:{row['id']}"
        city, country = places(row["location"])
        keys.append(key)
        values.append(
            dict(
                row,
                description=row["description"]
                .encode("utf-8")[:8192]
                .decode("utf-8", "ignore"),
                key=key,
                sid=sid,
                city=city,
                country=country,
                platform=src["platform"],
                source_url=url,
                company=company,
            )
        )
    with db.cursor() as cur:
        cur.executemany(
            """INSERT INTO catalogue_jobs
        (company,id,title,location,url,description,seen,active,posted_at,source_id,
        source_url,platform,first_seen,last_seen,verification,employment_type,apply_url,remote,city,country)
        VALUES(%(company)s,%(key)s,%(title)s,%(location)s,%(url)s,%(description)s,
        now()::text,true,%(posted_at)s,%(sid)s,%(source_url)s,%(platform)s,now(),now(),'verified',%(employment)s,%(apply_url)s,%(remote)s,%(city)s,%(country)s)
        ON CONFLICT(company,id) DO UPDATE SET title=excluded.title,location=excluded.location,
        url=excluded.url,description=excluded.description,seen=excluded.seen,active=true,
        posted_at=excluded.posted_at,last_seen=now(),verification='verified',
        city=excluded.city,country=excluded.country,apply_url=excluded.apply_url,remote=excluded.remote,employment_type=excluded.employment_type,source_url=excluded.source_url""",
            values,
        )
    db.execute(
        """UPDATE catalogue_jobs SET active=false,verification='closed'
        WHERE source_id=%s AND active AND NOT(id=ANY(%s))""",
        (sid, keys),
    )


if __name__ == "__main__":
    main(save)
