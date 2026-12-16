"""Two prefix slices per previously unavailable host and index. Only retain slugs."""

import json
import time
from pathlib import Path
import httpx
from ops.cdx import HOSTS, slug
from worker.boards import public

INDEXES = ("CC-MAIN-2026-47", "CC-MAIN-2026-43")
PREFIXES = ("in", "te")
OUT = Path("ops/retry_slugs.json")
CACHE = Path(".cdx-prefixes.json")


def collect():
    done = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    for index in INDEXES:
        endpoint = f"https://index.commoncrawl.org/{index}-index"
        for platform in ("lever", "workable", "smartrecruiters"):
            host = HOSTS[platform]
            for prefix in PREFIXES:
                key = "/".join((index, platform, prefix))
                if key in done:
                    continue
                time.sleep(5)
                public(endpoint)
                try:
                    r = httpx.get(
                        endpoint,
                        params={
                            "url": host + "/" + prefix,
                            "matchType": "prefix",
                            "fl": "url",
                            "output": "json",
                            "pageSize": 1,
                            "page": 0,
                        },
                        headers={
                            "User-Agent": "CareerAgent/1.0 (+https://github.com/atharvtamboli/CareerAgent)"
                        },
                        timeout=40,
                        trust_env=False,
                    )
                    if r.status_code in (429, 503):
                        print(key, "deferred", r.status_code)
                        return
                    r.raise_for_status()
                    found = {
                        slug(host, json.loads(line)["url"])
                        for line in r.text.splitlines()
                    }
                    done[key] = sorted(
                        s for s in found if s and s.lower().startswith(prefix)
                    )
                    temp = CACHE.with_suffix(".tmp")
                    temp.write_text(json.dumps(done))
                    temp.replace(CACHE)
                    OUT.write_text(json.dumps(done, indent=2))
                    print(key, len(done[key]))
                except (httpx.HTTPError, ValueError, KeyError) as e:
                    print(
                        key,
                        type(e).__name__,
                        getattr(getattr(e, "response", None), "status_code", None),
                    )


if __name__ == "__main__":
    collect()
