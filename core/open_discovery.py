"""Keyless discovery adapters; results are candidates, never verified openings.

Operator-only use. No candidate URL is fetched and no data is published here.
SearXNG is a separately configured, trusted service; no public instance fallback.
"""

from dataclasses import asdict, dataclass
import json
import re
from urllib.parse import urlsplit

import httpx


@dataclass(frozen=True)
class Candidate:
    source: str
    title: str
    url: str
    status: str = "needs_review"


ATS_ENDPOINTS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{slug}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{slug}",
}


def board_candidates(payload, limit=1000):
    """Read job-boards' boards.json shape, without activating any employer."""
    if not isinstance(payload, dict) or not 1 <= limit <= 10000:
        raise ValueError("Invalid registry or limit")
    found = {}
    for kind, template in ATS_ENDPOINTS.items():
        slugs = payload.get(kind, [])
        if not isinstance(slugs, list):
            raise ValueError("Expected list of board slugs")
        for slug in slugs:
            if not isinstance(slug, str) or not re.fullmatch(
                r"[A-Za-z0-9_-]{1,100}", slug
            ):
                continue
            url = template.format(slug=slug)
            found.setdefault(url, Candidate(kind, slug, url))
            if len(found) >= limit:
                return list(found.values())
    return list(found.values())


def search_candidates(payload, domains, limit=30):
    """Normalize allowed-domain links returned by SearXNG, not job listings."""
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise ValueError("Invalid search response")
    if not 1 <= limit <= 100:
        raise ValueError("Invalid result limit")
    domains = tuple(d.strip().lower().rstrip(".") for d in domains if d.strip())
    if not domains:
        raise ValueError("Operator-approved search domains required")
    found = {}
    for row in payload["results"]:
        if not isinstance(row, dict):
            continue
        url, title = row.get("url"), row.get("title")
        if (
            not isinstance(url, str)
            or not isinstance(title, str)
            or not title.strip()
            or len(url) > 2048
        ):
            continue
        try:
            u = urlsplit(url)
            host = (u.hostname or "").lower().rstrip(".")
            if (
                u.scheme != "https"
                or u.username
                or u.password
                or u.port not in (None, 443)
                or not any(host == d or host.endswith("." + d) for d in domains)
            ):
                continue
        except ValueError:
            continue
        clean = u._replace(fragment="").geturl()
        found.setdefault(clean, Candidate("searxng", title.strip()[:500], clean))
        if len(found) >= limit:
            break
    return list(found.values())


def search_searxng(base_url, query, domains, *, transport=None):
    """One bounded search on an operator-configured SearXNG instance."""
    u = urlsplit(base_url)
    if (
        u.scheme not in ("http", "https")
        or not u.hostname
        or u.username
        or u.password
        or u.query
        or u.fragment
    ):
        raise ValueError("Invalid trusted SearXNG endpoint")
    if not query.strip() or len(query) > 160:
        raise ValueError("Search query must be 1-160 characters")
    domains = tuple(domains)
    if not any(d.strip() for d in domains):
        raise ValueError("Operator-approved search domains required")
    with httpx.Client(
        timeout=10, follow_redirects=False, trust_env=False, transport=transport
    ) as client:
        with client.stream(
            "GET",
            base_url.rstrip("/") + "/search",
            params={"q": query, "format": "json", "categories": "general"},
        ) as response:
            response.raise_for_status()
            data = bytearray()
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data) > 2_000_000:
                    raise ValueError("Search response exceeded 2 MB")
    return search_candidates(json.loads(data), domains)


def serialize(candidates):
    return [asdict(candidate) for candidate in candidates]
