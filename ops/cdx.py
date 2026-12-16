"""Only URL slugs from one pinned Common Crawl index page per host."""

import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from worker.boards import public

INDEX = "CC-MAIN-2026-47"
HOSTS = {
    "greenhouse": "boards.greenhouse.io",
    "lever": "jobs.lever.co",
    "ashby": "jobs.ashbyhq.com",
    "workable": "apply.workable.com",
    "smartrecruiters": "jobs.smartrecruiters.com",
}


def slug(host, url):
    u = urlsplit(url)
    first = u.path.split("/")[1] if u.path.startswith("/") else ""
    if (
        u.hostname == host
        and re.fullmatch("[a-zA-Z0-9_-]{2,80}", first)
        and first.lower()
        not in {"embed", "jobs", "api", "assets", "careers", "static", "job"}
    ):
        return first


if __name__ == "__main__":
    cache = Path(".cdx-" + INDEX + ".json")
    found = json.loads(cache.read_text()) if cache.exists() else {}
    endpoint = f"https://index.commoncrawl.org/{INDEX}-index"
    for platform, host in HOSTS.items():
        if platform in found:
            continue
        public(endpoint)
        time.sleep(5)
        try:
            r = httpx.get(
                endpoint,
                params={
                    "url": host,
                    "matchType": "host",
                    "output": "json",
                    "fl": "url",
                    "pageSize": 1,
                    "page": 0,
                },
                headers={
                    "User-Agent": "CareerAgent/1.0 (+https://github.com/atharvtamboli/CareerAgent)"
                },
                timeout=50,
                trust_env=False,
            )
            if r.status_code in (429, 503):
                print("deferred", r.status_code)
                break
            r.raise_for_status()
            found[platform] = sorted(
                {
                    s
                    for line in r.text.splitlines()
                    if (s := slug(host, json.loads(line)["url"]))
                }
            )
            cache.write_text(json.dumps(found, indent=2))
            print(platform, len(found[platform]))
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            print(
                platform,
                type(exc).__name__,
                getattr(getattr(exc, "response", None), "status_code", None),
            )
