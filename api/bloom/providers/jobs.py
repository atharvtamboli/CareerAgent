import html
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import anyio
import httpx

from api.bloom.schemas.jobs import Job
from api.bloom.services.skills import mentions


@dataclass(frozen=True)
class Board:
    company: str
    source: str
    endpoint: str
    host: str
    slug: str


DIRECTORY: dict[str, list[str]] = json.loads(
    Path(__file__).with_name("employers.json").read_text()
)


def board_for(company: str, url: str) -> Board | None:
    parsed = urlsplit(url)
    host = parsed.netloc
    slug = parsed.path.strip("/").split("/")[-1]
    if host == "job-boards.greenhouse.io":
        endpoint = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
        if company == "Groww":
            endpoint += "?content=true"
            host = "job-boards.eu.greenhouse.io"
        return Board(company, "Greenhouse", endpoint, host, slug)
    if host == "jobs.lever.co":
        return Board(
            company,
            "Lever",
            f"https://api.lever.co/v0/postings/{slug}?mode=json",
            host,
            slug,
        )
    if host == "jobs.ashbyhq.com":
        return Board(
            company,
            "Ashby",
            f"https://api.ashbyhq.com/posting-api/job-board/{slug}",
            host,
            slug,
        )
    if host.endswith(".myworkdayjobs.com"):
        tenant = host.split(".")[0]
        return Board(
            company,
            "Workday",
            f"https://{host}/wday/cxs/{tenant}/{slug}/jobs",
            host,
            slug,
        )
    if host == "jobs.smartrecruiters.com":
        return Board(
            company,
            "SmartRecruiters",
            f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100",
            host,
            slug,
        )
    if host.endswith(".oraclecloud.com"):
        query = f"onlyData=true&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber={slug},sortBy=POSTING_DATES_DESC,limit=100,offset=0"
        return Board(
            company,
            "Oracle",
            f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?{query}",
            host,
            slug,
        )
    if host == "www.amazon.jobs":
        return Board(
            company,
            "Amazon",
            url + "/en/search.json?sort=recent&result_limit=100",
            host,
            "",
        )
    if host == "www.google.com" and company == "Google":
        return Board(
            company, "Google", url.rstrip("/") + "/jobs/results?sort_by=date", host, ""
        )
    return None


BOARDS = tuple(
    board
    for name, urls in DIRECTORY.items()
    for url in urls
    if (board := board_for(name, url))
)
EARLY = re.compile(
    r"\b(intern(ship)?s?|new grad(uate)?s?|graduate|junior|entry.level|apprentice(ship)?|campus)\b",
    re.I,
)


def clean(value: object, limit: int = 200) -> str:
    return " ".join(value[:limit].split()) if isinstance(value, str) else ""


def normalize(board: Board, row: dict) -> Job | None:
    posted_at = None
    try:
        if board.source == "Lever" and isinstance(row.get("createdAt"), (int, float)):
            posted_at = datetime.fromtimestamp(row["createdAt"] / 1000, timezone.utc)
        else:
            stamp = (
                row.get("first_published")
                if board.source == "Greenhouse"
                else row.get("publishedAt")
            )
            if isinstance(stamp, str):
                parsed_date = datetime.fromisoformat(stamp)
                if parsed_date.tzinfo:
                    posted_at = parsed_date.astimezone(timezone.utc)
    except (OverflowError, OSError, ValueError):
        pass  # An undated listing can still appear in unrestricted searches.
    if board.source == "Greenhouse":
        title, url = row.get("title"), row.get("absolute_url")
        if company_id := row.get("id"):
            if str(company_id).isdigit() and board.company != "Groww":
                url = f"https://{board.host}/{board.slug}/jobs/{company_id}"
        location = (row.get("location") or {}).get("name")
        body = re.sub(
            r"<[^<>]{1,500}>", " ", html.unescape(clean(row.get("content"), 40000))
        )
    elif board.source == "Lever":
        title, url = row.get("text"), row.get("hostedUrl")
        location = (row.get("categories") or {}).get("location")
        sections = row.get("lists") or []
        body = (
            clean(row.get("descriptionPlain"), 20000)
            + " "
            + " ".join(
                re.sub(r"<[^<>]{1,500}>", " ", clean(section.get("content"), 4000))
                for section in sections[:10]
                if isinstance(section, dict)
            )
        )
    else:
        if row.get("isListed") is False:
            return None
        title, url = row.get("title"), row.get("jobUrl")
        location = row.get("location")
        body = clean(row.get("descriptionPlain"), 40000)
    title = clean(title)
    if not title or not isinstance(url, str) or len(url) > 1000:
        return None
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != board.host
        or not re.fullmatch(
            rf"/{board.slug}/(?:jobs/)?[a-zA-Z0-9-]+/?", parsed.path, re.I
        )
    ):
        return None
    return Job(
        title=title,
        company=board.company,
        source=board.source,
        posted_at=posted_at,
        location=clean(location) or "Location unspecified",
        url=parsed._replace(query="", fragment="").geturl(),
        description=body,
        skills=mentions(title + " " + body),
        early_career=bool(EARLY.search(title)),
    )


async def fetch_board(client: httpx.AsyncClient, board: Board) -> list[Job]:
    # Requests use fixed public URLs only. No student information is accepted here.
    extended = board.source not in {"Greenhouse", "Ashby", "Lever"}
    options = {}
    if board.source == "Workday":
        options["json"] = {
            "limit": 20,
            "offset": 0,
            "searchText": "",
            "appliedFacets": {},
        }
    with anyio.fail_after(12):
        async with client.stream(
            "POST" if options else "GET", board.endpoint, **options
        ) as response:
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.aiter_bytes(chunk_size=65536):
                if len(data) + len(chunk) > 8_000_000:
                    raise ValueError("Board too large")
                data.extend(chunk)
    if extended:
        from api.bloom.providers.directory_jobs import listings

        return listings(board, data)
    payload = json.loads(data)
    rows = payload if board.source == "Lever" else payload.get("jobs")
    if not isinstance(rows, list) or len(rows) > 2000:
        raise ValueError("Invalid board")
    jobs = []
    for row in rows:
        if isinstance(row, dict):
            try:
                job = normalize(board, row)
            except (ValueError, AttributeError, TypeError):
                continue
            if job:
                jobs.append(job)
    if rows and not jobs:
        raise ValueError("No valid listings")
    return jobs
