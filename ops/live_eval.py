"""Export real public catalogue review rows. Never overwrite a labelled sheet."""

import csv
from collections import defaultdict
from itertools import combinations
import os
from pathlib import Path
import random
import sys

import psycopg
from psycopg.rows import dict_row
from core.cluster import identity, norm
from core.discovery_search import search

ROOT = Path("docs/eval")
QUERIES = [
    "intern",
    "software engineer",
    "machine learning",
    "data scientist",
    "data engineer",
    "product manager",
    "backend",
    "frontend",
    "operations",
    "marketing",
    "analyst",
    "security",
    "sales",
    "design",
    "customer success",
    "finance",
    "manager India",
    "engineer India",
    "remote engineer",
    "AI",
]
LABEL = "relevant? y/n"
DUP = "duplicate? y/n"


def clean(value):
    value = " ".join(str(value or "Unknown").split())
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value


def brief(r):
    company = (
        (r["unverified_slug"] + " (name unverified)")
        if r.get("unverified_slug")
        else r["company"]
    )
    return [
        clean(r["title"]),
        clean(company),
        clean(r["location"]),
        r.get("apply_url") or r["url"],
    ]


def write(name, header, rows):
    path = ROOT / name
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as f:
            if any(r[-1].strip() for r in list(csv.reader(f))[1:]):
                raise ValueError("Labelled review file already exists")
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def pairs(rows):
    groups = defaultdict(list)
    nearby = defaultdict(list)
    for row in rows:
        key = identity(row)
        if key:
            groups[key].append(row)
        if norm(row["company"]) not in ("unknown", "") and norm(row["title"]):
            nearby[norm(row["company"]), norm(row["title"])].append(row)
    rng = random.Random(173)
    positives = [("merged", a[0], a[1]) for a in groups.values() if len(a) > 1]
    rng.shuffle(positives)
    candidates = []
    neighbours = []
    for batch in nearby.values():
        for a, b in combinations(batch[:30], 2):
            if identity(a) and identity(a) == identity(b):
                continue
            if norm(a["location"]) == norm(b["location"]):
                candidates.append(("candidate", a, b))
                break
    for batch in nearby.values():
        for a, b in combinations(batch[:30], 2):
            if norm(a["location"]) != norm(b["location"]) and a["url"] != b["url"]:
                neighbours.append(("near", a, b))
                break
    rng.shuffle(candidates)
    rng.shuffle(neighbours)
    chosen = (positives + candidates)[:100] + neighbours[:100]
    print("merged groups available", len(positives), "review rows", len(chosen))
    return [[kind, a["id"], *brief(a), b["id"], *brief(b), ""] for kind, a, b in chosen]


def export():
    ROOT.mkdir(exist_ok=True, parents=True)
    with psycopg.connect(
        os.environ["DATABASE_URL"].replace("+asyncpg", ""), row_factory=dict_row
    ) as db:
        rows = db.execute("""SELECT id,company,title,location,apply_url,url,city,country,(SELECT slug FROM sources WHERE sources.id=source_id AND name_verified=false) AS unverified_slug
         FROM catalogue_jobs WHERE active ORDER BY company COLLATE "C",id COLLATE "C" """).fetchall()
    write(
        "dedup_review.csv",
        [
            "decision",
            "id_a",
            "job_a",
            "company_a",
            "location_a",
            "url_a",
            "id_b",
            "job_b",
            "company_b",
            "location_b",
            "url_b",
            DUP,
        ],
        pairs(rows),
    )
    results = []
    for query in QUERIES:
        hits = search(rows, query)[:20]
        if len(hits) < 20:
            print(query, len(hits))
        results.extend([query, *brief(row), ""] for row in hits)
    write(
        "relevance_review.csv",
        ["query", "job", "company", "location", "link", LABEL],
        results,
    )
    print("returned", len(results))


def score():
    for name, label in [("dedup_review.csv", DUP), ("relevance_review.csv", LABEL)]:
        with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
            groups = defaultdict(list)
            for r in csv.DictReader(f):
                value = r[label].strip().lower()
                if value not in ("", "y", "n"):
                    raise ValueError("Use y or n only")
                groups[r["decision"] if label == DUP else r["query"]].append(value)
        if label == DUP:
            values = [v for v in groups["merged"] if v]
            print(
                "Labelled merge precision",
                values.count("y") / len(values) if values else "not measured",
                len(values),
            )
        else:
            scores = [
                values.count("y") / 20
                for values in groups.values()
                if len(values) == 20 and all(values)
            ]
            print(
                "Precision@20",
                sum(scores) / len(scores) if scores else "not measured",
                "complete queries",
                len(scores),
            )


if __name__ == "__main__":
    if sys.argv[1:] == ["export"]:
        export()
    elif sys.argv[1:] == ["score"]:
        score()
    else:
        raise SystemExit("Use export or score")
