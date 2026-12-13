"""Local career discovery pilot. Run python career.py to refresh the dashboard."""
import html
import json
import sqlite3
import sys
import urllib.request
import hashlib
import subprocess
import time
import uuid
import random
from dataclasses import dataclass, asdict
from contextlib import closing, nullcontext
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from job_description import clean_lines, description_points, html_text

from api.bloom.providers.jobs import DIRECTORY, BOARDS, fetch_board
ROOT = Path(__file__).resolve().parent
SOURCES = {
    "Cloudflare": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/cloudflare/jobs?content=true"),
    "Palantir": ("lever", "https://api.lever.co/v0/postings/palantir?mode=json"),
    "Drivetrain": ("lever", "https://api.lever.co/v0/postings/drivetrain?mode=json"),
    "Enterpret": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/enterpret/jobs?content=true"),
    "Forma.ai": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/formaaiinc3/jobs?content=true"),
    "Certa": ("ashby", "https://api.ashbyhq.com/posting-api/job-board/certa"),
    "Outmarket AI": ("ashby", "https://api.ashbyhq.com/posting-api/job-board/outmarket"),
    "Fam": ("lever", "https://api.lever.co/v0/postings/fampay?mode=json"),
    "Wayground": ("lever", "https://api.lever.co/v0/postings/Wayground?mode=json"),
    "Merkle Science": ("lever", "https://api.lever.co/v0/postings/merklescience?mode=json"),
    "Razorpay": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/razorpaysoftwareprivatelimited/jobs?content=true"),
    "Karya": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/karya/jobs?content=true"),
    "Instawork": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/instawork/jobs?content=true"),
    "Konovo": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/konovo/jobs?content=true"),
    "HackerRank": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/hackerrank/jobs?content=true"),
    "Glance": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/glance/jobs?content=true"),
    "CommerceIQ": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/commerceiq/jobs?content=true"),
    "Zinnov": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/zinnov/jobs?content=true"),
    "Landor": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/landor/jobs?content=true"),
    "Prodigal": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/prodigal/jobs?content=true"),
    "Media Arts Lab": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/mediaartslab/jobs?content=true"),
    "Stable Money": ("lever", "https://api.lever.co/v0/postings/stable-money1?mode=json"),
    "Sprinto": ("lever", "https://api.lever.co/v0/postings/Sprinto?mode=json"),
    "G-P": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/globalizationpartners/jobs?content=true"),
    "Zeta": ("lever", "https://api.lever.co/v0/postings/zeta?mode=json"),
    "Paytm": ("lever", "https://api.lever.co/v0/postings/paytm?mode=json"),
    "Zynga Early Careers": ("greenhouse", "https://boards-api.greenhouse.io/v1/boards/zyngaearlycareers/jobs?content=true"),
}


def canonical(name):
    return "".join(c for c in name.casefold() if c.isalnum())

known = {canonical(name): name for name in SOURCES}
for board in BOARDS:
    name = known.setdefault(canonical(board.company),board.company)
    SOURCES.setdefault(name,("directory",board.endpoint))


@dataclass(frozen=True)
class Posting:
    title: str
    location: str
    url: str
    description: str
    metadata: dict

    def __getitem__(self, index):
        return (self.title, self.location, self.url, self.description)[index]


def normalize(kind, payload):
    records = payload["jobs"] if kind in ("greenhouse", "ashby") else payload
    if not isinstance(records, list):
        raise ValueError("Invalid posting list")
    jobs = {}
    for row in records:
        categories = row.get("categories") or {}
        metadata = {
            "apply_url": row.get("applyUrl") or row.get("absolute_url") or row.get("jobUrl") or row.get("hostedUrl"),
            "workplace": row.get("workplaceType") or ("remote" if row.get("isRemote") is True else None),
            "employment_type": row.get("employmentType") or categories.get("commitment"),
            "locations": row.get("secondaryLocations") or categories.get("allLocations") or [],
            "compensation": row.get("compensation") or row.get("salaryRange"),
            "published_at": row.get("publishedAt") or row.get("first_published") or (datetime.fromtimestamp(row["createdAt"]/1000,timezone.utc).isoformat() if isinstance(row.get("createdAt"),(float,int)) else None),
            "updated_at": row.get("updated_at"),
            "created_at": row.get("createdAt"),
        }
        if kind == "greenhouse":
            title, url = row["title"], row["absolute_url"]
            location = (row.get("location") or {}).get("name", "")
            description = html_text(row.get("content"))
        elif kind == "ashby":
            if not row.get("isListed", True):
                continue
            title, url = row["title"], row["jobUrl"]
            location = row.get("location", "")
            description = row.get("descriptionPlain") or html_text(row.get("descriptionHtml"))
        else:
            title, url = row["text"], row["hostedUrl"]
            location = (row.get("categories") or {}).get("location", "")
            sections = [row.get("descriptionPlain") or html_text(row.get("description"))]
            for item in row.get("lists", []):
                sections.extend((html_text(item.get("text")), html_text(item.get("content"))))
            sections.append(row.get("additionalPlain") or html_text(row.get("additional")))
            description = "\n".join(sections)
        if urlsplit(url).scheme != "https" or not urlsplit(url).hostname or not title.strip():
            raise ValueError("Invalid posting URL or title")
        extra_locations=[]
        for item in metadata["locations"]:
            if isinstance(item,str):
                extra_locations.append(item)
            elif isinstance(item,dict) and isinstance(item.get("location"),str):
                extra_locations.append(item["location"])
        location="; ".join(dict.fromkeys(x for x in [location,*extra_locations] if x))
        jobs[str(row.get("id") or url)] = Posting(title, location or "", url, clean_lines(description), metadata)
    return jobs


def fetch_http(item):
    company, (kind, url) = item
    if kind == "directory":
        import anyio, httpx
        async def collect():
            jobs = {}
            async with httpx.AsyncClient(timeout=10,trust_env=False) as client:
                for board in BOARDS:
                    if canonical(board.company) != canonical(company):
                        continue
                    for job in await fetch_board(client,board):
                        key = hashlib.sha256(job.url.split("?")[0].encode()).hexdigest()
                        jobs[key] = Posting(job.title,job.location,job.url,job.description or ", ".join(job.skills),{"published_at":job.posted_at.isoformat() if job.posted_at else None})
            return jobs
        try:
            return company, anyio.run(collect), None
        except Exception as error:
            return company, {}, type(error).__name__
    class SameHostRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            target=urlsplit(newurl)
            if target.scheme!="https" or target.netloc!=urlsplit(url).netloc:
                raise ValueError("Unexpected source redirect")
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    try:
        opener=urllib.request.build_opener(SameHostRedirect())
        with opener.open(url, timeout=15) as response:
            if urlsplit(response.geturl()).hostname != urlsplit(url).hostname:
                raise ValueError("Unexpected source redirect")
            data = response.read(16 * 1024 * 1024 + 1)
            if len(data) > 16 * 1024 * 1024:
                raise ValueError("Source response too large")
            return company, normalize(kind, json.loads(data)), None
    except Exception as error:
        return company, {}, str(error)[:500]


def fetch(item):
    """Enforce a wall-clock bound, including DNS and slow responses."""
    company, (kind, url) = item
    try:
        result = subprocess.run([sys.executable, str(ROOT / "career.py"), "--fetch", company, kind, url],
                                capture_output=True, timeout=45, check=True)
        payload = json.loads(result.stdout)
        return company, {key: Posting(**value) for key, value in payload["jobs"].items()}, payload["error"]
    except subprocess.TimeoutExpired:
        return company, {}, "Source exceeded 45 second deadline"
    except (subprocess.CalledProcessError, ValueError, OSError):
        return company, {}, "Source worker failed"


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS jobs(company TEXT, id TEXT, title TEXT, location TEXT,
            url TEXT, description TEXT, seen TEXT, active INTEGER, PRIMARY KEY(company,id));
        CREATE TABLE IF NOT EXISTS health(company TEXT PRIMARY KEY, attempted TEXT, error TEXT);
        CREATE TABLE IF NOT EXISTS discovered_sources(company TEXT PRIMARY KEY, kind TEXT NOT NULL, url TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS job_metadata(company TEXT, id TEXT, data TEXT NOT NULL, content_hash TEXT NOT NULL,
            first_seen TEXT NOT NULL, PRIMARY KEY(company,id));
        CREATE TABLE IF NOT EXISTS job_versions(company TEXT, id TEXT, content_hash TEXT, data TEXT, observed TEXT,
            PRIMARY KEY(company,id,content_hash));
        CREATE TABLE IF NOT EXISTS source_state(company TEXT PRIMARY KEY, last_success TEXT, suspicious_hash TEXT);
        CREATE TABLE IF NOT EXISTS source_registry(company TEXT PRIMARY KEY, kind TEXT, endpoint TEXT,
            careers_url TEXT, focus TEXT, publication_review TEXT);
        CREATE TABLE IF NOT EXISTS source_tasks(company TEXT PRIMARY KEY, state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
            next_attempt REAL DEFAULT 0, lease_until REAL DEFAULT 0, attempt_id TEXT, error TEXT);
        CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS active_jobs_idx ON jobs(active,company,title);
    """)
    with db:
        db.execute("INSERT OR IGNORE INTO schema_migrations VALUES(1,?)", (datetime.now(timezone.utc).isoformat(),))
        db.execute("""INSERT OR IGNORE INTO source_state(company,last_success)
                      SELECT company,MAX(seen) FROM jobs GROUP BY company""")
        if not db.execute("SELECT 1 FROM schema_migrations WHERE version=2").fetchone():
            legacy=db.execute("""SELECT j.company,j.id,j.title,j.location,j.url,j.description,j.seen
                FROM jobs j LEFT JOIN job_metadata m ON m.company=j.company AND m.id=j.id WHERE m.id IS NULL""").fetchall()
            for company,key,title,location,url,description,seen in legacy:
                data=json.dumps(dict(title=title,location=location,url=url,description=description,metadata={}),sort_keys=True)
                digest=hashlib.sha256(data.encode()).hexdigest()
                db.execute("INSERT OR IGNORE INTO job_metadata VALUES(?,?,?,?,?)",(company,key,"{}",digest,seen))
                db.execute("INSERT OR IGNORE INTO job_versions VALUES(?,?,?,?,?)",(company,key,digest,data,seen))
            db.execute("INSERT OR IGNORE INTO schema_migrations VALUES(2,?)",(datetime.now(timezone.utc).isoformat(),))
        focus = {"Instawork":"Hardware and operations","HackerRank":"Software and AI","Karya":"AI and research",
                 "Landor":"Design and business","Media Arts Lab":"Advertising","Prodigal":"Marketing and finance",
                 "Stable Money":"Business and finance","Sprinto":"Finance and operations","Zinnov":"Marketing",
                 "CommerceIQ":"Software","Konovo":"Quality and healthcare","Glance":"Design and software",
                 "G-P":"Product and analytics","Zeta":"Product and fintech","Paytm":"Product and finance",
                 "Zynga Early Careers":"Design and games"}
        for name,urls in DIRECTORY.items():
            if canonical(name) not in known:
                db.execute("INSERT OR IGNORE INTO source_registry VALUES(?,?,?,?,?,?)",(name,"link-only",urls[0],urls[0],"General","Careers link only"))
        for company,(kind,endpoint) in registered_sources(db).items():
            slug = urlsplit(endpoint).path.rstrip("/").split("/")[-1] if kind != "greenhouse" else urlsplit(endpoint).path.split("/")[-2]
            careers = DIRECTORY[company][0] if kind=="directory" else {"greenhouse":"https://job-boards.greenhouse.io/","lever":"https://jobs.lever.co/",
                       "ashby":"https://jobs.ashbyhq.com/"}[kind]+slug
            db.execute("INSERT OR IGNORE INTO source_registry VALUES(?,?,?,?,?,?)",
                       (company,kind,endpoint,careers,focus.get(company,"General"),"Public feed; hosted reuse review pending"))
        try:
            db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS job_search USING fts5(company UNINDEXED,id UNINDEXED,title,description)")
            if not db.execute("SELECT 1 FROM job_search LIMIT 1").fetchone():
                db.execute("INSERT INTO job_search SELECT company,id,title,description FROM jobs WHERE active=1")
        except sqlite3.OperationalError:
            pass


def record(db, company, jobs, error, now, *, commit=True):
    with db if commit else nullcontext():
        previous = db.execute("SELECT count(*) FROM jobs WHERE company=? AND active=1", (company,)).fetchone()[0]
        if error is None and previous >= 10 and len(jobs) < previous * .2:
            digest = hashlib.sha256(json.dumps(sorted(jobs)).encode()).hexdigest()
            state = db.execute("SELECT suspicious_hash FROM source_state WHERE company=?", (company,)).fetchone()
            if not state or state[0] != digest:
                error = "Unusually small snapshot; waiting for confirmation"
                db.execute("""INSERT INTO source_state(company,suspicious_hash) VALUES(?,?)
                            ON CONFLICT(company) DO UPDATE SET suspicious_hash=excluded.suspicious_hash""",(company,digest))
        db.execute("INSERT OR REPLACE INTO health VALUES(?,?,?)", (company, now, error))
        if error is None:
            db.execute("UPDATE jobs SET active=0 WHERE company=?", (company,))
            db.executemany("INSERT OR REPLACE INTO jobs VALUES(?,?,?,?,?,?,?,1)",
                           [(company, key, *tuple(job[i] for i in range(4)), now) for key, job in jobs.items()])
            for key, job in jobs.items():
                details = job.metadata if isinstance(job, Posting) else {}
                encoded = json.dumps({"title":job[0],"location":job[1],"url":job[2],
                                      "description":job[3],"metadata":details}, sort_keys=True)
                digest = hashlib.sha256(encoded.encode()).hexdigest()
                db.execute("""INSERT INTO job_metadata VALUES(?,?,?,?,?) ON CONFLICT(company,id)
                            DO UPDATE SET data=excluded.data, content_hash=excluded.content_hash""",
                           (company,key,json.dumps(details),digest,now))
                db.execute("INSERT OR IGNORE INTO job_versions VALUES(?,?,?,?,?)",(company,key,digest,encoded,now))
            db.execute("""INSERT INTO source_state(company,last_success,suspicious_hash) VALUES(?,?,NULL)
                        ON CONFLICT(company) DO UPDATE SET last_success=excluded.last_success,suspicious_hash=NULL""",(company,now))
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='job_search'").fetchone():
                db.execute("DELETE FROM job_search WHERE company=?",(company,))
                db.execute("INSERT INTO job_search SELECT company,id,title,description FROM jobs WHERE company=? AND active=1",(company,))
    return error


def render(db):
    esc = html.escape
    blocks = ['<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Career Agent</title>',
              '<style>body{font:16px/1.5 system-ui;max-width:850px;margin:auto;padding:24px;color:#18312b;background:#fafbf8}summary{cursor:pointer;padding:12px 0}details{border-bottom:1px solid #c9d7ce}a{color:#00634e}</style><main><h1>Career Agent</h1><h2>Source health</h2>']
    for company, attempted, error in db.execute("SELECT * FROM health ORDER BY company"):
        status = "Refresh failed · " + error if error else "Updated"
        blocks.append(f"<p>{esc(company)} · {esc(status)} · {esc(attempted)}</p>")
    rows = db.execute("SELECT company,title,location,url,description,seen FROM jobs WHERE active=1 ORDER BY company,title").fetchall()
    blocks.append(f"<h2>Openings ({len(rows)})</h2>")
    for company,title,location,url,description,seen in rows:
        points = "".join(f"<li>{esc(point)}</li>" for point in description_points(description))
        blocks.append(f"<details><summary>{esc(title)} · {esc(company)} · {esc(location)}</summary><ul>{points}</ul><p>Last seen {esc(seen)}</p><a href='{esc(url)}'>View employer posting</a></details>")
    return "\n".join(blocks) + "</main>"


def registered_sources(db):
    sources = dict(SOURCES)
    for company, kind, url in db.execute("SELECT company,kind,url FROM discovered_sources"):
        sources.setdefault(company, (kind, url))
    return sources


def stale_sources(db, now=None):
    now=now or datetime.now(timezone.utc)
    stale=set()
    for company,last_success in db.execute("SELECT company,last_success FROM source_state"):
        try:
            stamp=datetime.fromisoformat(last_success)
            if stamp.tzinfo is None:
                stamp=stamp.replace(tzinfo=timezone.utc)
            if (now-stamp).total_seconds()>48*3600:
                stale.add(company)
        except (ValueError,TypeError):
            continue
    return stale


def enqueue_refresh(database, companies=None):
    with closing(sqlite3.connect(database or ROOT / "career.sqlite", timeout=20)) as db:
        initialize(db)
        names = companies if companies is not None else registered_sources(db)
        with db:
            db.executemany("""INSERT INTO source_tasks(company,state) VALUES(?,'queued')
                ON CONFLICT(company) DO UPDATE SET state='queued',attempts=0,next_attempt=0,error=NULL
                WHERE source_tasks.state IN ('succeeded','failed') AND source_tasks.next_attempt<=?""",
                [(name,time.time()) for name in names])


def has_pending(database):
    with closing(sqlite3.connect(database, timeout=20)) as db:
        initialize(db)
        now = time.time()
        return db.execute("""SELECT 1 FROM source_tasks WHERE (state='queued' AND next_attempt<=?)
            OR (state='running' AND lease_until<=?) LIMIT 1""",(now,now)).fetchone() is not None


def refresh(database=None, *, enqueue=True):
    database = database or ROOT / "career.sqlite"
    if enqueue:
        enqueue_refresh(database)
    failures = 0
    stop_at=time.monotonic()+300
    with closing(sqlite3.connect(database, timeout=20)) as db:
        initialize(db)
        sources = registered_sources(db)
        with ThreadPoolExecutor(max_workers=6) as pool:
            from concurrent.futures import as_completed
            while time.monotonic()<stop_at:
                now = time.time()
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    tasks = db.execute("""SELECT company,attempts FROM source_tasks WHERE
                        (state='queued' AND next_attempt<=?) OR (state='running' AND lease_until<=?)
                        LIMIT 6""",(now,now)).fetchall()
                    claimed = {}
                    for company, attempts in tasks:
                        if company not in sources or attempts >= 3:
                            db.execute("UPDATE source_tasks SET state='failed',error='Attempts exhausted or source unavailable' WHERE company=?",(company,))
                            continue
                        token = uuid.uuid4().hex
                        db.execute("""UPDATE source_tasks SET state='running',attempts=attempts+1,
                                      lease_until=?,attempt_id=? WHERE company=?""",(now+90,token,company))
                        claimed[company] = (token,attempts+1)
                if not tasks:
                    break
                futures = [pool.submit(fetch,(company,sources[company])) for company in claimed]
                for future in as_completed(futures):
                    company, jobs, error = future.result()
                    token, attempts = claimed[company]
                    with db:
                        db.execute("BEGIN IMMEDIATE")
                        current = db.execute("SELECT attempt_id,state FROM source_tasks WHERE company=?",(company,)).fetchone()
                        if current != (token,"running"):
                            continue
                        # A task completion and its data snapshot commit together.
                        error = record(db, company, jobs, error, datetime.now(timezone.utc).isoformat(timespec="seconds"), commit=False)
                        retry = error and attempts < 3 and "403" not in error and "404" not in error
                        db.execute("""UPDATE source_tasks SET state=?,next_attempt=?,lease_until=0,error=? WHERE company=?""",
                                   ("queued" if retry else "failed" if error else "succeeded",
                                    time.time()+30*attempts+random.uniform(0,5) if retry else
                                    time.time()+86400 if error and ("403" in error or "404" in error) else 0,error,company))
                    print(company, error or f"{len(jobs)} postings", flush=True)
                    failures += error is not None
    return int(bool(failures))


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--fetch":
        company, jobs, error = fetch_http((sys.argv[2],(sys.argv[3],sys.argv[4])))
        sys.stdout.buffer.write(json.dumps({"jobs":{key:asdict(value) for key,value in jobs.items()},"error":error}).encode("utf-8"))
        sys.exit(0)
    status = refresh()
    from retrieval import index_vectors
    print("New public vectors:", index_vectors(ROOT / "career.sqlite"), flush=True)
    sys.exit(status)
