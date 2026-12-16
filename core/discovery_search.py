"""Literal query terms with curated phrase aliases, no external query calls."""

import re
from datetime import datetime, timezone
from core.cluster import cluster, norm
from core.locations import places

GROUPS = [
    ("ml", "machine learning"),
    ("ai", "artificial intelligence"),
    ("genai", "generative ai", "generative artificial intelligence", "gen ai"),
    ("nlp", "natural language processing"),
    ("llm", "llms", "large language model", "large language models"),
    ("rag", "retrieval augmented generation", "retrieval-augmented generation"),
    ("intern", "interns", "internship", "internships"),
    ("sde", "software development engineer", "software engineer"),
    ("cv", "computer vision"),
    ("ds", "data science", "data scientist"),
]


def patterns(query):
    terms = norm(query)
    result = []
    for group in GROUPS[2:] + GROUPS[:2]:
        expr = re.compile(
            r"(?<!\w)(?:"
            + "|".join(map(re.escape, sorted(group, key=len, reverse=True)))
            + r")(?!\w)",
            re.I,
        )
        if expr.search(terms):
            result.append(expr)
            terms = expr.sub(" ", terms)
    return result + [re.compile(re.escape(t), re.I) for t in terms.split()]


def age(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return None
        days = (datetime.now(timezone.utc) - dt).days
        return days if days >= 0 else None
    except (AttributeError, TypeError, ValueError):
        return None


def search(rows, q, location="", days=0, employment="", workplace="", role=""):
    terms = patterns(q)
    found = []
    for row in rows:
        place = norm(row["location"])
        title = norm(row["title"])
        city, country = (
            (row.get("city"), row.get("country")) if "country" in row else places(place)
        )
        if norm(location) == "india":
            if country != "India" and not re.search(r"\bindia\b", place):
                continue
        elif norm(location) not in place and norm(location) not in (
            norm(city),
            norm(country),
        ):
            continue
        if (
            workplace
            and not (workplace == "remote" and row.get("remote"))
            and workplace not in place + " " + title
        ):
            continue
        if role and not re.search(r"\bintern(?:ship)?s?\b", title):
            continue
        if employment and norm(employment).replace("-", " ") != norm(
            row.get("employment_type")
        ):
            continue
        if days and (
            age(row.get("posted_at")) is None or age(row["posted_at"]) >= days
        ):
            continue
        if all(t.search(" ".join((title, place, norm(row["company"])))) for t in terms):
            found.append(row)
    return cluster(found)
