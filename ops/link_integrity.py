"""Deterministic HEAD sample. No redirect following or retained response body."""

from concurrent.futures import ThreadPoolExecutor
from collections import Counter, defaultdict
import time
import os
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
import httpx
import psycopg
from worker.boards import public

HOSTS = (
    "jobs.ashbyhq.com",
    "boards.greenhouse.io",
    "job-boards.greenhouse.io",
    "job-boards.eu.greenhouse.io",
    "jobs.lever.co",
)
UA = "CareerAgent"


def probe(batch):
    host, urls = batch
    result = {}
    delay = 2
    with httpx.Client(
        headers={"User-Agent": UA}, timeout=8, follow_redirects=False, trust_env=False
    ) as client:
        try:
            robots = "https://" + host + "/robots.txt"
            public(robots)
            r = client.get(robots)
            policy = RobotFileParser()
            if r.status_code == 404:
                policy.allow_all = True
            elif r.status_code == 200 and "<html" not in r.text.lower():
                policy.parse(r.text.splitlines())
                rate = policy.request_rate(UA)
                delay = max(
                    delay, policy.crawl_delay(UA) or 0, rate.seconds if rate else 0
                )
            else:
                return result
        except (ValueError, OSError, httpx.HTTPError):
            return result
        for url in urls:
            if not policy.can_fetch(UA, url) or delay > 30:
                continue
            try:
                time.sleep(delay)
                if public(url) != host:
                    continue
                response = client.head(url)
                code = response.status_code
                if code in (405, 501):
                    time.sleep(delay)
                    public(url)
                    with client.stream(
                        "GET", url, headers={"Range": "bytes=0-0"}
                    ) as res:
                        code = res.status_code
                if code in (429, 503):
                    break
                result[url] = code
            except (ValueError, OSError, httpx.HTTPError):
                continue
    return result


def classify(code):
    if code in (404, 410):
        return "dead"
    if 200 <= code < 300:
        return "alive"
    if code in (301, 302, 303, 307, 308):
        return "redirected"
    return "inconclusive"


def main():
    batches = defaultdict(list)
    with psycopg.connect(os.environ["DATABASE_URL"].replace("+asyncpg", "")) as db:
        urls = [
            row[0]
            for row in db.execute(
                """SELECT u FROM
        (SELECT DISTINCT coalesce(apply_url,url) AS u FROM catalogue_jobs
          WHERE active AND verification='verified') t
        WHERE split_part(u,'/',3)=ANY(%s) ORDER BY md5(u) LIMIT 200""",
                (list(HOSTS),),
            )
        ]
        if len(urls) != 200:
            raise ValueError("Insufficient sample")
        db.commit()
        for url in urls:
            batches[urlsplit(url).hostname].append(url)
        results = {}
        with ThreadPoolExecutor(max_workers=5) as pool:
            for part in pool.map(probe, batches.items()):
                results.update(part)
        counts = Counter()
        for url in urls:
            code = results.get(url, 0)
            counts[classify(code)] += 1
            if code:
                db.execute(
                    """INSERT INTO discovery_link_checks VALUES(md5(%s),now(),%s,%s)
                    ON CONFLICT(url_hash) DO UPDATE SET code=excluded.code,checked_at=now(),
                    consecutive_dead=CASE WHEN excluded.code IN (404,410) THEN
                    discovery_link_checks.consecutive_dead+1 ELSE 0 END
                    WHERE discovery_link_checks.checked_at<=now()-interval '24 hours'""",
                    (url, code, int(code in (404, 410))),
                )
        # Mark link state only. The worker owns vacancy expiry after a complete scan.
        db.execute("""UPDATE catalogue_jobs j SET verification=CASE
            WHEN c.consecutive_dead>=2 THEN 'dead_link' ELSE 'verified' END
            FROM discovery_link_checks c WHERE md5(coalesce(j.apply_url,j.url))=c.url_hash
            AND j.active AND (c.consecutive_dead>=2 OR (c.code BETWEEN 200 AND 299 AND j.verification='dead_link'))""")
    print(counts)
    Path("docs/eval").mkdir(parents=True, exist_ok=True)
    Path("docs/eval/link_summary.json").write_text(
        json.dumps(
            dict(
                sample=len(urls),
                counts=counts,
                hosts={k: len(v) for k, v in batches.items()},
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
