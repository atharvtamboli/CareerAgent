"""Adapters for Workable public accounts and SmartRecruiters public postings."""

import re
from urllib.parse import urlsplit

BASE = {
    "workable": "https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true",
    "smartrecruiters": "https://api.smartrecruiters.com/v1/companies/{slug}/postings?destination=PUBLIC&limit=100",
}


def payload(get, url):
    r = get(url)
    r.raise_for_status()
    if (
        r.status_code != 200
        or "application/json" not in r.headers.get("content-type", "").lower()
        or "content-range" in r.headers
    ):
        raise ValueError("partial")
    return r.json()


def scan_public(platform, slug, get, public):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", slug):
        raise ValueError("slug")
    endpoint = BASE[platform].format(slug=slug)
    data = payload(get, endpoint)
    rows = []
    seen = set()
    if platform == "workable":
        jobs = data["jobs"]
        if (
            not isinstance(jobs, list)
            or data.get("next")
            or data.get("hasMore")
            or data.get("total", len(jobs)) != len(jobs)
            or data.get("error")
        ):
            raise ValueError("partial")
    else:
        jobs = []
        total = data["totalFound"]
        if type(total) != int or not 0 <= total <= 5000:
            raise ValueError("count")
        while True:
            page = data["content"]
            if (
                not isinstance(page, list)
                or data["offset"] != len(jobs)
                or data["totalFound"] != total
            ):
                raise ValueError("partial")
            jobs.extend(page)
            if len(jobs) == total:
                break
            if not page or len(jobs) > total:
                raise ValueError("partial")
            data = payload(get, endpoint + "&offset=" + str(len(jobs)))
    for j in jobs:
        if platform == "workable":
            key = j["shortcode"]
            title = j["title"]
            name = data.get("name")
            link = j["url"]
            apply = j.get("application_url")
            loc = ", ".join(
                dict.fromkeys(
                    v for v in (j.get("city"), j.get("state"), j.get("country")) if v
                )
            )
            remote = j.get("telecommuting") is True
            employment = j.get("employment_type")
            posted = j.get("published_on")
            desc = j.get("description") or ""
        else:
            key = j["id"]
            title = j["name"]
            company = j["company"]
            ident = company["identifier"]
            if ident.casefold() != slug.casefold() or not re.fullmatch(
                "[0-9]+", str(key)
            ):
                raise ValueError("mismatched board")
            name = company.get("name")
            link = f"https://jobs.smartrecruiters.com/{ident}/{key}"
            apply = None
            place = j.get("location") or {}
            loc = place.get("fullLocation") or ", ".join(
                x
                for x in (place.get("city"), place.get("region"), place.get("country"))
                if x
            )
            remote = place.get("remote") is True
            employment = (j.get("typeOfEmployment") or {}).get("label")
            posted = j.get("releasedDate")
            desc = ""
        if not key or str(key) in seen or not title.strip():
            raise ValueError("invalid posting")
        seen.add(str(key))
        for u in (link, apply):
            if u is not None:
                parsed = urlsplit(u)
                if parsed.scheme != "https" or parsed.netloc not in {
                    "jobs.smartrecruiters.com",
                    "apply.workable.com",
                    "www.workable.com",
                }:
                    raise ValueError("unexpected posting URL")
                if len(seen) == 1:
                    public(u)
        if not link:
            raise ValueError("missing link")
        rows.append(
            dict(
                id=str(key),
                title=title,
                company=name,
                url=link,
                apply_url=apply,
                location=loc or "Unknown",
                remote=remote,
                employment=employment.lower().replace("-", " ") if employment else None,
                posted_at=posted,
                description=desc,
            )
        )
    return endpoint, rows
