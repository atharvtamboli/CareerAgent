"""Optional web discovery. Search hits are leads until verified at the employer."""
import json
import hashlib
import os
import re
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


def board_source(link):
    """Map supported public career-board links to fixed official API hosts."""
    url = urlsplit(link)
    if url.scheme != "https" or url.username or url.password:
        return None
    slug = url.path.strip("/").split("/")[0]
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", slug):
        return None
    if url.netloc in ("job-boards.greenhouse.io", "boards.greenhouse.io"):
        return slug, "greenhouse", f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    if url.netloc == "jobs.lever.co":
        return slug, "lever", f"https://api.lever.co/v0/postings/{slug}?mode=json"
    if url.netloc == "jobs.ashbyhq.com":
        return slug, "ashby", f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
    return None


def discover(query):
    tavily = os.environ.get("TAVILY_API_KEY")
    if tavily and query:
        return tavily_search(query, tavily)
    key = os.environ.get("BRAVE_SEARCH_API_KEY")
    if not key or not query:
        return []
    params = urlencode({"q": query + " jobs careers apply", "count": 15})
    request = Request("https://api.search.brave.com/res/v1/web/search?" + params,
                      headers={"X-Subscription-Token": key, "Accept": "application/json"})
    with urlopen(request, timeout=15) as response:
        payload = json.load(response)
    return [item for item in payload.get("web", {}).get("results", [])
            if urlsplit(item.get("url", "")).scheme == "https"]


def tavily_search(query, key):
    now = datetime.now(timezone.utc)
    day, month = now.date().isoformat(), now.strftime("%Y-%m")
    normalized = hashlib.sha256(" ".join(query.casefold().split()).encode()).hexdigest()
    path = Path(__file__).resolve().parent / "search.sqlite"
    with closing(sqlite3.connect(path, timeout=10)) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS search_cache(query TEXT, day TEXT, results TEXT,
                PRIMARY KEY(query, day));
            CREATE TABLE IF NOT EXISTS search_usage(day TEXT PRIMARY KEY, count INTEGER);
        """)
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""DELETE FROM search_cache WHERE day < ?
                OR length(query) != 64 OR query GLOB '*[^0-9a-f]*'""", (day,))
            db.execute("DELETE FROM search_usage WHERE day < ?", (month + "-01",))
            cached = db.execute("SELECT results FROM search_cache WHERE query=? AND day=?", (normalized, day)).fetchone()
            if cached:
                return json.loads(cached[0])
            daily = db.execute("SELECT COALESCE(SUM(count),0) FROM search_usage WHERE day=?", (day,)).fetchone()[0]
            monthly = db.execute("SELECT COALESCE(SUM(count),0) FROM search_usage WHERE day LIKE ?", (month+"%",)).fetchone()[0]
            if daily >= 20 or monthly >= 500:
                raise RuntimeError("Search budget reached")
            db.execute("INSERT INTO search_usage VALUES(?,1) ON CONFLICT(day) DO UPDATE SET count=count+1", (day,))
        body = json.dumps({"query": query + " official employer careers job application", "search_depth": "basic",
                           "max_results": 15, "auto_parameters": False,
                           "exclude_domains": ["youtube.com", "instagram.com", "facebook.com", "tiktok.com"],
                           "include_answer": False, "include_raw_content": False}).encode()
        request = Request("https://api.tavily.com/search", data=body,
                          headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        with urlopen(request, timeout=20) as response:
            payload = json.load(response)
        results = [{"url": item["url"], "title": item.get("title", ""), "description": item.get("content", "")}
                   for item in payload.get("results", []) if urlsplit(item.get("url", "")).scheme == "https"]
        with db:
            db.execute("INSERT OR REPLACE INTO search_cache VALUES(?,?,?)", (normalized, day, json.dumps(results)))
        return results
