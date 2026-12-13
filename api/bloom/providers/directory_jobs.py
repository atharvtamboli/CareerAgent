"""Normalize a recent page from each large careers board into the shared public feed."""

import json
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from api.bloom.providers.jobs import Board, EARLY, clean
from api.bloom.schemas.jobs import Job
from api.bloom.services.skills import mentions


def posting_date(value):
    if not value:
        return None
    now = datetime.now(timezone.utc)
    text = str(value)
    if text in {"Posted Today", "Posted Yesterday"}:
        return now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
            days=int(text.endswith("Yesterday"))
        )
    days = re.fullmatch(r"Posted (\d+) Days? Ago", text)
    if days:
        return now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
            days=int(days[1])
        )
    try:
        if isinstance(value, (float, int)):
            return datetime.fromtimestamp(value, timezone.utc)
        result = (
            datetime.strptime(text, "%B %d, %Y")
            if "," in text
            else datetime.fromisoformat(text)
        )
        return result if result.tzinfo else result.replace(tzinfo=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def rows(board, data):
    base = "https://" + board.host
    if board.source == "Google":
        match = re.search(
            rb"AF_initDataCallback\(\{key: 'ds:1'.*?data:(.*?), sideChannel:",
            data,
            re.S,
        )
        if not match:
            raise ValueError("Unrecognized Google careers page")
        for row in json.loads(match[1])[0] or []:
            if len(row) < 10 or not row[0]:
                continue
            stamp = next((row[i][0] for i in (13, 12) if len(row) > i and row[i]), None)
            places = ", ".join(
                loc[0] for loc in row[9] or [] if loc and isinstance(loc[0], str)
            )
            yield (
                row[1],
                places,
                f"{base}/about/careers/applications/jobs/results/{row[0]}",
                stamp,
                "",
            )
        return
    payload = json.loads(data)
    if board.source == "Workday":
        for row in payload["jobPostings"]:
            path = row.get("externalPath", "")
            if path.startswith("/job/"):
                yield (
                    row.get("title"),
                    row.get("locationsText"),
                    base + "/" + board.slug + path,
                    row.get("postedOn"),
                    "",
                )
    elif board.source == "SmartRecruiters":
        for row in payload["content"]:
            location = row.get("location") or {}
            places = ", ".join(
                filter(None, (location.get("city"), location.get("country")))
            )
            yield (
                row.get("name"),
                places,
                f"{base}/{board.slug}/{row['id']}",
                row.get("releasedDate"),
                "",
            )
    elif board.source == "Oracle":
        for group in payload["items"]:
            for row in group.get("requisitionList") or []:
                url = f"{base}/hcmUI/CandidateExperience/en/sites/{board.slug}/job/{row['Id']}"
                yield (
                    row.get("Title"),
                    row.get("PrimaryLocation"),
                    url,
                    row.get("PostedDate"),
                    row.get("ShortDescriptionStr"),
                )
    elif board.source == "Amazon":
        for row in payload["jobs"]:
            path = row.get("job_path") or ""
            if path.startswith("/"):
                yield (
                    row.get("title"),
                    row.get("location"),
                    base + path,
                    row.get("posted_date"),
                    row.get("basic_qualifications"),
                )


def listings(board: Board, data: bytes) -> list[Job]:
    jobs = []
    for title, location, url, date, details in rows(board, data):
        title = clean(title)
        if not title or urlsplit(url).netloc != board.host or len(url) > 1000:
            continue
        jobs.append(
            Job(
                company=board.company,
                title=title,
                url=url,
                location=clean(location) or "Location unspecified",
                source=board.source,
                early_career=bool(EARLY.search(title)),
                posted_at=posting_date(date),
                description=clean(details, 4000),
                skills=mentions(title + " " + clean(details, 4000)),
            )
        )
    return jobs
