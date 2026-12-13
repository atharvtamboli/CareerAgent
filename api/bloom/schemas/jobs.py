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
    description: str = ""
