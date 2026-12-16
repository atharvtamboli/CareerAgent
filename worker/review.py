"""Run one bounded review or refresh session against the shared PostgreSQL DB."""

import os
import re
import sys

import httpx
import psycopg
from psycopg.rows import dict_row
from ops.registry import REV, report
from worker.boards import scan


def run(db, budget, save=None, pull=scan, platform="", ingest=None, recover=False):
    status = "approved" if save else ("rejected" if recover else "pending")
    session = db.execute(
        "INSERT INTO discovery_sessions DEFAULT VALUES RETURNING id"
    ).fetchone()["id"]
    from worker import boards

    for _ in range(min(60, budget)):
        if pull is scan and boards.remaining <= 0:
            break
        with db.transaction():
            src = db.execute(
                """SELECT s.* FROM sources s LEFT JOIN source_health h ON s.id=h.source_id
            WHERE status=%s AND (NOT %s OR h.error='missing company') AND (%s='' OR platform=%s) AND upstream_rev IN (%s,'CC-MAIN-2026-47','CC-MAIN-2026-43','india-v1') AND coalesce(h.next_run,now())<=now()
            ORDER BY h.next_run NULLS FIRST,s.id LIMIT 1 FOR UPDATE OF s SKIP LOCKED""",
                (status, recover, platform, platform, REV),
            ).fetchone()
            if not src:
                break
            sid = src["id"]
            try:
                url, rows = pull(src["platform"], src["slug"])
                if not save and not rows:
                    raise ValueError("empty board")
                if not save:
                    name = (rows[0].get("company") or "").strip()
                    verified = bool(name and name.casefold() != "unknown")
                    if not verified:
                        name = None
                    if src["policy"].startswith("India:"):
                        expected = src["policy"].split(":", 1)[1]
                        if not verified or name.casefold() != expected.casefold():
                            raise ValueError("company mismatch")
            except (
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
                httpx.HTTPError,
                OSError,
            ) as exc:
                if str(exc) == "Request budget exhausted":
                    break
                outcome = type(exc).__name__
                if isinstance(exc, httpx.HTTPStatusError):
                    outcome = f"HTTP {exc.response.status_code}"
                elif str(exc) in (
                    "unsupported public API",
                    "empty board",
                    "missing company",
                    "company mismatch",
                    "count",
                    "incomplete",
                    "expected JSON",
                ):
                    outcome = str(exc)
                if not save:
                    db.execute(
                        "UPDATE sources SET status='rejected' WHERE id=%s", (sid,)
                    )
                db.execute(
                    """INSERT INTO source_health(source_id,last_failure,error,failures,next_run)
                VALUES(%s,now(),%s,1,now()+interval '5 min')
                ON CONFLICT(source_id) DO UPDATE SET last_failure=now(),error=excluded.error,
                failures=source_health.failures+1,next_run=now()+interval '5 min'*power(2,least(source_health.failures+1,7))""",
                    (sid, outcome),
                )
            else:
                if save:
                    save(db, src, url, rows)
                else:
                    db.execute(
                        "UPDATE sources SET status='approved',name_verified=%s,company=%s WHERE id=%s",
                        (verified, name, sid),
                    )
                    if ingest:
                        ingest(
                            db,
                            dict(src, company=name, name_verified=verified),
                            url,
                            rows,
                        )
                india = sum(
                    bool(re.search(r"\bindia\b", r["location"], re.I)) for r in rows
                )
                db.execute(
                    """INSERT INTO source_health(source_id,last_success,job_count,india,remote,next_run)
                VALUES(%s,now(),%s,%s,%s,now()+%s::interval)
                ON CONFLICT(source_id) DO UPDATE SET last_success=now(),job_count=excluded.job_count,
                india=excluded.india,remote=excluded.remote,error=NULL,failures=0,next_run=excluded.next_run""",
                    (
                        sid,
                        len(rows),
                        india,
                        sum(r["remote"] for r in rows),
                        "6 hours" if save or ingest else "0 seconds",
                    ),
                )
                outcome = "refreshed" if save else "approved"
            db.execute(
                "INSERT INTO discovery_tasks VALUES(%s,%s,%s)", (session, sid, outcome)
            )
    db.execute("UPDATE discovery_sessions SET finished=now() WHERE id=%s", (session,))


def main(save=None):
    with psycopg.connect(
        os.environ["DATABASE_URL"].replace("+asyncpg", ""),
        autocommit=True,
        row_factory=dict_row,
    ) as db:
        if db.execute("SELECT pg_try_advisory_lock(815924) AS ok").fetchone()["ok"]:
            from worker.catalogue import save as ingest

            run(
                db,
                int(sys.argv[1]) if len(sys.argv) > 1 else 10,
                save,
                ingest=None if save else ingest,
            )
            report(db)


if __name__ == "__main__":
    main()
