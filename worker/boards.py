"""Strict, serialized public-board scans. No arbitrary request destinations."""

import ipaddress
import os
import re
import socket
import time
from urllib.parse import urlsplit


import httpx
from core.open_discovery import ATS_ENDPOINTS

limits = {}
remaining = int(os.getenv("BOARD_REQUEST_LIMIT", "60"))


def public(url):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or not u.hostname
        or u.username is not None
        or u.port not in (None, 443)
    ):
        raise ValueError("unsafe URL")
    for addr in socket.getaddrinfo(u.hostname, 443, type=socket.SOCK_STREAM):
        ip = ipaddress.ip_address(addr[4][0])
        if not ip.is_global or ip.is_multicast:
            raise ValueError("nonpublic address")
    return u.hostname


def get(url, delay=2):
    global remaining
    if remaining <= 0:
        raise ValueError("Request budget exhausted")
    remaining -= 1
    host = public(url)
    wait = limits.get(host, 0) - time.monotonic()
    if wait > 30:
        raise ValueError("host cooling down")
    time.sleep(max(wait, 0))
    limits[host] = time.monotonic() + delay
    res = httpx.get(
        url,
        timeout=10,
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": "CareerAgent"},
    )
    if res.status_code in (429, 503):
        retry = res.headers.get("retry-after", "60")
        limits[host] = time.monotonic() + (
            max(60, int(retry)) if retry.isdigit() else 86400
        )
    return res


def scan(platform, slug):
    if not re.fullmatch("[a-zA-Z0-9_-]{1,100}", slug):
        raise ValueError("slug")
    from worker.public_ats import BASE, scan_public

    if platform in BASE:
        return scan_public(platform, slug, get, public)
    if platform not in ATS_ENDPOINTS:
        raise ValueError("unsupported public API")
    url = ATS_ENDPOINTS[platform].format(slug=slug)
    # Fixed documented posting endpoints only. No arbitrary or HTML URLs.
    res = get(url)
    if "application/json" not in res.headers.get("content-type", "").lower():
        res.raise_for_status()
        raise ValueError("expected JSON")
    res.raise_for_status()
    if res.status_code != 200 or "next" in res.links or "content-range" in res.headers:
        raise ValueError("partial")
    data = res.json()
    rows = parse(platform, data)
    if rows and platform == "greenhouse" and not rows[0].get("company"):
        meta = get(url.split("/jobs?", 1)[0])
        if meta.status_code == 200 and "application/json" in meta.headers.get(
            "content-type", ""
        ):
            rows[0]["company"] = meta.json().get("name")
    if rows and platform == "ashby" and isinstance(data.get("companyName"), str):
        rows[0]["company"] = data["companyName"]
    return url, rows


def parse(platform, data):
    jobs = data if platform == "lever" else data["jobs"]
    if not isinstance(jobs, list) or (
        isinstance(data, dict)
        and (data.get("next") or data.get("hasMore") or data.get("success") is False)
    ):
        raise ValueError("incomplete")
    if platform == "greenhouse" and data["meta"]["total"] != len(jobs):
        raise ValueError("count")
    rows = []
    hosts = set()
    for j in jobs:
        if platform == "ashby" and j.get("isListed") is False:
            continue
        if platform == "lever":
            loc = j["categories"].get("location")
            typ = j["categories"].get("commitment")
            title, url = j["text"], j["hostedUrl"]
            desc = j.get("descriptionPlain")
            posted = None
        elif platform == "ashby":
            loc, typ = j.get("location"), j.get("employmentType")
            title, url = j["title"], j["jobUrl"]
            desc, posted = j.get("descriptionPlain"), j.get("publishedAt")
        else:
            loc, typ = (j.get("location") or {}).get("name"), None
            title, url = j["title"], j["absolute_url"]
            desc, posted = j.get("content"), j.get("first_published")
        if not title or not j["id"] or not isinstance(title, str):
            raise ValueError("invalid posting")
        if urlsplit(url).netloc not in hosts:
            public(url)
            hosts.add(urlsplit(url).netloc)
        elif urlsplit(url).scheme != "https":
            raise ValueError("scheme")
        apply = j.get("applyUrl")
        if apply:
            if urlsplit(apply).netloc not in hosts:
                public(apply)
                hosts.add(urlsplit(apply).netloc)
            elif urlsplit(apply).scheme != "https":
                raise ValueError("scheme")
        rows.append(
            dict(
                id=str(j["id"]),
                title=title,
                url=url,
                apply_url=apply,
                location=" ".join((loc or "").split()) or "Unknown",
                employment=re.sub(r"[\s_-]+", " ", typ.lower()).strip()
                if typ
                else None,
                description=desc or "",
                posted_at=posted,
                company=j.get("company_name")
                if platform == "greenhouse"
                else j.get("companyName"),
                remote=j.get("isRemote") is True
                or j.get("workplaceType") == "remote"
                or bool(re.search(r"\bremote\b", loc or "", re.I)),
            )
        )
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate")
    return rows
