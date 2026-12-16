"""Strict, serialized public-board scans. No arbitrary request destinations."""

import ipaddress
import re
import socket
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from core.open_discovery import ATS_ENDPOINTS

limits = {}
rules = {}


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
    url = ATS_ENDPOINTS[platform].format(slug=slug)
    host = urlsplit(url).hostname
    if host not in rules:
        rules[host] = RobotFileParser()
        res = get("https://" + host + "/robots.txt")
        robot = RobotFileParser()
        if res.status_code != 404:
            res.raise_for_status()
            if res.status_code != 200 or "<html" in res.text.lower():
                raise ValueError("robots")
            robot.parse(res.text.splitlines())
        else:
            robot.allow_all = True
        rules[host] = robot
    robot = rules[host]
    if not robot.can_fetch("CareerAgent", url):
        raise ValueError("robots denied")
    rate = robot.request_rate("CareerAgent")
    delay = max(2, robot.crawl_delay("CareerAgent") or 0, rate.seconds if rate else 0)
    if delay > 30:
        raise ValueError("rate")
    limits[host] = (
        limits.get(host, 0) + max(0, delay - 2)
        if host not in scanned
        else limits.get(host, 0)
    )
    scanned.add(host)
    res = get(url, delay)
    res.raise_for_status()
    if res.status_code != 200 or "next" in res.links or "content-range" in res.headers:
        raise ValueError("partial")
    return url, parse(platform, res.json())


scanned = set()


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
        rows.append(
            dict(
                id=str(j["id"]),
                title=title,
                url=url,
                location=" ".join((loc or "").split()) or "Unknown",
                employment=re.sub(r"[\s_-]+", " ", typ.lower()).strip()
                if typ
                else None,
                description=desc or "",
                posted_at=posted,
                company=j.get("company_name") if platform == "greenhouse" else None,
                remote=j.get("isRemote") is True
                or j.get("workplaceType") == "remote"
                or bool(re.search(r"\bremote\b", loc or "", re.I)),
            )
        )
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate")
    return rows
