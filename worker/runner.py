"""Only owner-approved, built-in ATS endpoints may be polled."""

import os, signal, time, uuid, json
from datetime import datetime, timezone
from threading import Event
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
import httpx, psycopg
from psycopg.rows import dict_row
from pilot.career import SOURCES, fetch
from core.matching import rank_jobs
from pilot.phase4 import deadline_for


def retrieve(company):
    _, url = SOURCES[company]
    from core.open_discovery import ATS_ENDPOINTS
    from worker.boards import public
    import re

    public(url)
    if not any(
        re.fullmatch(
            re.escape(t).replace(re.escape("{slug}"), "[a-zA-Z0-9_-]{1,100}"), url
        )
        for t in ATS_ENDPOINTS.values()
    ):
        robots = RobotFileParser()
        res = httpx.get(
            "https://" + urlsplit(url).netloc + "/robots.txt",
            timeout=6,
            follow_redirects=False,
        )
        if res.status_code != 404:
            if res.status_code != 200:
                raise ValueError
            robots.parse(res.text.splitlines())
            if not robots.can_fetch("*", url) or (robots.crawl_delay("*") or 0) > 300:
                raise ValueError
    _, jobs, error = fetch((company, SOURCES[company]))
    if error or not jobs:
        raise ValueError
    return jobs


def tick(db, approved, clock=time.time, pull=retrieve):
    now = clock()
    stamp = datetime.fromtimestamp(now, timezone.utc)
    token = uuid.uuid4().hex
    with db.transaction():
        for co in sorted(approved):
            db.execute(
                "INSERT INTO source_tasks(company,state,next_attempt) VALUES(%s,'queued',%s) ON CONFLICT DO NOTHING",
                (co, now),
            )
        task = db.execute(
            """SELECT * FROM source_tasks WHERE company=ANY(%s) AND
        ((state='queued' AND next_attempt<=%s) OR (state='running' AND lease_until<=%s))
        ORDER BY next_attempt LIMIT 1 FOR UPDATE SKIP LOCKED""",
            (list(approved), now, now),
        ).fetchone()
        if not task:
            return None
        company = task["company"]
        db.execute(
            "UPDATE source_tasks SET state='running',lease_until=%s,attempt_id=%s WHERE company=%s",
            (now + 300, token, company),
        )
    try:
        jobs = pull(company)
        rows = [
            dict(
                company=company,
                id=str(k),
                title=j.title,
                location=j.location or "",
                url=j.url,
                description=j.description or "",
                posted_at=j.metadata.get("published_at"),
            )
            for k, j in jobs.items()
            if j.url.startswith("https://")
            and (deadline_for(j.description or "") or stamp.date()) >= stamp.date()
        ]
        if not rows:
            raise ValueError
    except (KeyError, ValueError, OSError, httpx.HTTPError):
        rows = []
    with db.transaction():
        if not db.execute(
            "SELECT company FROM source_tasks WHERE company=%s AND attempt_id=%s FOR UPDATE",
            (company, token),
        ).fetchone():
            return None
        attempts = 0 if rows else min(task["attempts"] + 1, 7)
        error = None if rows else "Unavailable or disallowed"
        if rows:
            db.execute(
                "UPDATE catalogue_jobs SET active=false WHERE company=%s AND source_id IS NULL",
                (company,),
            )
            for row in rows:
                db.execute(
                    """INSERT INTO catalogue_jobs(company,id,title,location,url,description,seen,active,posted_at) VALUES(%(company)s,%(id)s,%(title)s,%(location)s,%(url)s,%(description)s,%(seen)s,true,%(posted_at)s)
                ON CONFLICT(company,id) DO UPDATE SET title=excluded.title,location=excluded.location,url=excluded.url,description=excluded.description,seen=excluded.seen,posted_at=excluded.posted_at,active=true""",
                    dict(row, seen=stamp.isoformat()),
                )
            for profile in db.execute("""SELECT owner,fields FROM profiles WHERE confirmed=1 AND NOT EXISTS
            (SELECT 1 FROM alert_preferences a WHERE a.owner=profiles.owner AND matches=0)""").fetchall():
                uid = profile["owner"]
                for job, _, _ in rank_jobs(
                    rows, json.loads(profile["fields"]), "", True, use_semantics=True
                ):
                    db.execute(
                        """INSERT INTO career_alerts SELECT %s,%s,%s,'match','',%s,%s,%s,false WHERE NOT EXISTS
                    (SELECT 1 FROM job_feedback WHERE owner=%s AND company=%s AND job_id=%s AND state='dismissed') ON CONFLICT DO NOTHING""",
                        (
                            uid,
                            company,
                            job["id"],
                            job["title"],
                            job["url"],
                            stamp.isoformat(),
                            uid,
                            company,
                            job["id"],
                        ),
                    )
            for row in rows:
                due = deadline_for(row["description"])
                if due and 0 <= (due - stamp.date()).days <= 3:
                    db.execute(
                        """INSERT INTO career_alerts
                    SELECT f.owner,f.company,f.job_id,'deadline',%s,%s,%s,%s,false
                    FROM job_feedback f LEFT JOIN alert_preferences a ON f.owner=a.owner
                    WHERE f.company=%s AND f.job_id=%s AND f.state='saved' AND coalesce(a.deadlines,1)=1
                    ON CONFLICT DO NOTHING""",
                        (
                            due.isoformat(),
                            row["title"],
                            row["url"],
                            stamp.isoformat(),
                            company,
                            row["id"],
                        ),
                    )
        delay = 21600 if rows else min(21600, 300 * 2 ** (attempts - 1))
        db.execute(
            "INSERT INTO health VALUES(%s,%s,%s) ON CONFLICT(company) DO UPDATE SET attempted=excluded.attempted,error=excluded.error",
            (company, stamp.isoformat(), error),
        )
        db.execute(
            "UPDATE source_tasks SET state='queued',attempts=%s,next_attempt=%s,error=%s,lease_until=0 WHERE company=%s",
            (attempts, clock() + delay, error, company),
        )
    return bool(rows), max(0, now - task["next_attempt"])


if __name__ == "__main__":
    stop = Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    companies = (
        set(os.getenv("CAREER_APPROVED_SOURCES", "").split(",")) & SOURCES.keys()
    )
    while not stop.is_set():
        try:
            with psycopg.connect(
                os.environ["DATABASE_URL"].replace("+asyncpg", ""),
                row_factory=dict_row,
                autocommit=True,
            ) as db:
                while not stop.is_set():
                    stop.wait(3 if tick(db, companies) else 60)
        except psycopg.OperationalError:
            stop.wait(15)
