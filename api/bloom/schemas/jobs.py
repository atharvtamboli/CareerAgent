from datetime import datetime

from pydantic import BaseModel


class Job(BaseModel):
    title: str
    company: str
    source: str
    location: str
    url: str
    skills: list[str]
    early_career: bool
    posted_at: datetime | None = None


class JobFeed(BaseModel):
    jobs: list[Job]
    companies: list[str]
    careers: dict[str, list[str]]
    unavailable: list[str]
    checked_at: datetime


class MatchResult(BaseModel):
    skills: list[str]
    jobs: list[Job]
    scanned: int
    unavailable: list[str]
    checked_at: datetime
    pages_without_text: list[int]
