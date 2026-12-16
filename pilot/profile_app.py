"""Student accounts and CV review for the local Career Agent pilot."""
import hmac
import io
import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys
import time
from core.sandbox import limit_child
from contextlib import closing
from pathlib import Path
from datetime import datetime, timedelta
from urllib.parse import urlsplit
from zipfile import ZipFile

from docx import Document
from docx.table import Table
from flask import Flask, abort, g, redirect, render_template, request, session, url_for
from pypdf import PdfReader
from werkzeug.security import check_password_hash, generate_password_hash

from core.resume_profile import CHOICES, FIELDS, GROUPS, MULTILINE, repair_spacing, suggestions

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 2 * 1024 * 1024


from threading import BoundedSemaphore

# Pilot sessions end after this long regardless of activity (matches the API).
SESSION_SECONDS = 8 * 3600


def sign_in(owner):
    """Start a fresh session for an account; the issue time drives server-side expiry."""
    session.clear()
    session.permanent = True
    session["owner"] = owner
    session["issued"] = time.time()
from time import monotonic
from pilot.resume_ocr import OCRUnavailable, scanned_page_text
EXTRACT_SLOTS = BoundedSemaphore(2)

def extract(filename, data):
    if len(data)>LIMIT:
        raise ValueError("Document too large")
    suffix = Path(filename).suffix.lower()
    if suffix == ".txt":
        text = data.decode("utf-8-sig")
        if "\x00" in text:
            raise ValueError("Invalid text")
    elif suffix == ".pdf" and data.startswith(b"%PDF-"):
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted or len(reader.pages) > 20:
            raise ValueError("Unsupported PDF")
        pages = []
        deadline=monotonic()+15
        for number,page in enumerate(reader.pages,1):
            layout = page.extract_text(extraction_mode="layout") or page.extract_text() or ""
            if not layout.strip() and os.getenv("CAREER_TESSDATA"):
                from api.extraction import scan
                layout = scan(data,number)
            if not layout.strip() and not os.getenv("CAREER_TESSDATA") and page.images:
                try:
                    layout=scanned_page_text(data,[number-1],deadline).get(number-1,"")
                except OCRUnavailable:
                    layout=""
            pages.append(repair_spacing(layout))
        text = "\n".join(pages)
    elif suffix == ".docx":
        with ZipFile(io.BytesIO(data)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 12 * LIMIT:
                raise ValueError("Document too large")
        doc = Document(io.BytesIO(data))
        def read_blocks(container):
            for block in container.iter_inner_content():
                if isinstance(block, Table):
                    seen_cells = set()
                    for record in block.rows:
                        for cell in record.cells:
                            if cell._tc not in seen_cells:
                                seen_cells.add(cell._tc)
                                yield from read_blocks(cell)
                elif block.text.strip():
                    yield block.text

        lines = []
        for section in doc.sections:
            for header in (section.header, section.first_page_header, section.even_page_header):
                if not header.is_linked_to_previous:
                    lines.extend(read_blocks(header))
        lines.extend(read_blocks(doc))
        for section in doc.sections:
            for footer in (section.footer, section.first_page_footer, section.even_page_footer):
                if not footer.is_linked_to_previous:
                    lines.extend(read_blocks(footer))
        text = "\n".join(lines)
    else:
        raise ValueError("Unsupported format")
    if not text.strip() or len(text) > 100000:
        raise ValueError("Unreadable or oversized text")
    return text.strip()


def create_app(database=None, secret=None, jobs_database=None):
    app = Flask(__name__)
    hosted = os.environ.get("CAREER_ENV") == "production"
    secret = secret or os.environ.get("CAREER_SESSION_SECRET")
    from api.security import production, audit
    production(secret)
    app.config["SESSION_COOKIE_SECURE"] = hosted
    operators = set(os.environ.get("CAREER_OPERATOR_IDS", "").split(","))
    app.config.update(MAX_CONTENT_LENGTH=LIMIT + 65536, SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Lax",
                      PERMANENT_SESSION_LIFETIME=timedelta(seconds=SESSION_SECONDS))
    if os.environ.get("FORWARDED_ALLOW_IPS"):
        # Only behind a trusted reverse proxy: otherwise clients could forge their address.
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    dbpath = database or ROOT / "profiles.sqlite"
    jobpath = jobs_database or ROOT / "career.sqlite"
    def feed_summary():
        from pilot.career import initialize
        with closing(sqlite3.connect(jobpath)) as jobs:
            jobs.row_factory = sqlite3.Row
            initialize(jobs)
            health = jobs.execute("SELECT * FROM health ORDER BY company").fetchall()
            counts = dict(jobs.execute("SELECT company, count(*) FROM jobs WHERE active=1 GROUP BY company").fetchall())
            return health, counts

    @app.template_filter("date_label")
    def date_label(value):
        try:
            return datetime.fromisoformat(value).strftime("%d %b %Y")
        except (TypeError, ValueError):
            return value or "Unknown"

    @app.template_filter("time_label")
    def time_label(value):
        try:
            return datetime.fromisoformat(value).strftime("%d %b, %H:%M UTC")
        except (TypeError, ValueError):
            return value or "Unknown"

    @app.template_filter("job_type")
    def job_type(title):
        if re.search(r"\bintern(?:ship)?s?\b", title, re.I):
            return "Internship"
        if re.search(r"\b(new grad|graduate|entry.level|junior|trainee)\b", title, re.I):
            return "Early career"
        return "Job opening"

    @app.template_filter("initials")
    def initials(name):
        return "".join(word[0].upper() for word in name.split()[:2] if word) or "?"

    @app.template_filter("domain")
    def domain(value):
        return urlsplit(value).hostname or "Employer website"
    with closing(sqlite3.connect(dbpath)) as db, db:
        db.executescript("""
          CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY, secret TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS google_identities(subject TEXT PRIMARY KEY,owner INTEGER UNIQUE NOT NULL);
          CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY, email TEXT UNIQUE, password TEXT);
          CREATE TABLE IF NOT EXISTS deleted_accounts(id INTEGER PRIMARY KEY);
          CREATE TABLE IF NOT EXISTS profiles(owner INTEGER PRIMARY KEY, fields TEXT NOT NULL,
              evidence TEXT NOT NULL DEFAULT '', confirmed INTEGER NOT NULL DEFAULT 0);
          CREATE TABLE IF NOT EXISTS resume_pending(owner INTEGER PRIMARY KEY, evidence TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS profile_revisions(id INTEGER PRIMARY KEY, owner INTEGER NOT NULL,
              fields TEXT NOT NULL, evidence TEXT NOT NULL, provenance TEXT NOT NULL, created TEXT NOT NULL);
        """)
        db.execute("INSERT OR IGNORE INTO settings VALUES(1,?)", (secrets.token_hex(32),))
        db.execute("""INSERT INTO profile_revisions(owner,fields,evidence,provenance,created)
            SELECT owner,fields,evidence,'{}',? FROM profiles p WHERE confirmed=1
            AND NOT EXISTS(SELECT 1 FROM profile_revisions r WHERE r.owner=p.owner)""",(datetime.now().isoformat(),))
        app.secret_key = secret or db.execute("SELECT secret FROM settings WHERE id=1").fetchone()[0]

    @app.before_request
    def prepare():
        g.request_id = secrets.token_hex(16)
        g.db = sqlite3.connect(dbpath)
        g.db.row_factory = sqlite3.Row
        if session.get('owner') and g.db.execute('SELECT 1 FROM deleted_accounts WHERE id=?',(session['owner'],)).fetchone():
            session.clear()
        if session.get("owner"):
            # Server-side expiry: the signed cookie alone would be valid forever.
            issued = session.setdefault("issued", time.time())
            if not isinstance(issued, (int, float)) or time.time() - issued > SESSION_SECONDS:
                session.clear()
        g.operator = bool(session.get("owner")) and str(session["owner"]) in operators
        session.setdefault("csrf", secrets.token_hex(32))
        if request.method == "POST" and not hmac.compare_digest(
                request.form.get("csrf", "").encode(), session["csrf"].encode()):
            abort(400)
        if request.method == "POST" and request.path in {"/coach","/profile","/integrations","/auth/google"}:
            from pilot.release_limits import reserve_login
            owner = session.get("owner")
            address = None if owner else request.remote_addr or "local"
            if not reserve_login(g.db, address, f"{request.path}:{owner or request.remote_addr}", app.secret_key):
                abort(429)
        if request.endpoint == "profile" and "owner" not in session:
            return redirect(url_for("account"))

    @app.teardown_request
    def close(error):
        if "db" in g:
            g.db.close()

    @app.after_request
    def private(response):
        response.headers["X-Request-ID"] = g.request_id
        audit(g.request_id,request.method,response.status_code)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"

        if hosted:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    @app.route("/", methods=["GET", "POST"])
    @app.route("/account", methods=["GET", "POST"])
    def account():
        message = ""
        if request.method == "POST":
            email = request.form.get("email", "").strip().casefold()
            password = request.form.get("password", "")
            from pilot.release_limits import reserve_login
            if not reserve_login(g.db, request.remote_addr or "local", email[:254], app.secret_key):
                return render_template("account.html", message="Too many attempts. Try again in 15 minutes.", available=0, healthy=0), 429
            if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email)>254 or len(password)>256:
                message = "Enter a valid email and password."
            elif request.form.get("action") == "register":
                if len(password) < 12:
                    message = "Use at least 12 characters."
                else:
                    try:
                        with g.db:
                            owner = secrets.randbelow(2**52)+1
                            if g.db.execute('SELECT 1 FROM deleted_accounts WHERE id=?',(owner,)).fetchone():
                                raise sqlite3.IntegrityError('Reserved account ID')
                            g.db.execute("INSERT INTO accounts(id,email,password) VALUES(?,?,?)",
                                (owner,email, generate_password_hash(password)))
                            g.db.execute("INSERT INTO profiles(owner,fields) VALUES(?,?)", (owner, "{}"))
                    except sqlite3.IntegrityError:
                        message = "Account creation unavailable for this email."
                    else:
                        sign_in(owner)
                        return redirect(url_for("profile"))
            else:
                row = g.db.execute("SELECT * FROM accounts WHERE email=?", (email,)).fetchone()
                if row and check_password_hash(row["password"], password):
                    sign_in(row["id"])
                    return redirect(url_for("home"))
                message = "Email or password incorrect."
        if "owner" in session:
            return redirect(url_for("home"))
        health, counts = feed_summary()
        return render_template("account.html", message=message, available=sum(counts.values()),
                               healthy=sum(not source["error"] for source in health))

    @app.get("/api/v1/me/matches", endpoint="my_matches")
    @app.get("/openings")
    def openings():
        from pilot.career import initialize, stale_sources
        from pilot.phase4 import feedback_for, deadline_for, PILOT_TZ
        private_api = request.endpoint == "my_matches"
        if private_api and not session.get("owner"):
            abort(401)
        profile = g.db.execute("SELECT fields,confirmed FROM profiles WHERE owner=?", (session.get("owner"),)).fetchone()
        fields = json.loads(profile["fields"]) if profile and profile["confirmed"] else {}
        query = request.args.get("q", "").strip()
        mode = request.args.get("mode", "profile" if profile else "all")
        if private_api and mode not in ("profile", "review", "excluded"):
            abort(422)
        if mode not in ("profile","review","excluded","all"):
            mode = "profile"
        personalized = bool(profile) and mode != "all"
        terms = [term.strip() for term in re.split(r"[,;\n]", fields.get("skills", "") + "," + fields.get("roles", "")) if term.strip()]
        with closing(sqlite3.connect(jobpath)) as jobs:
            jobs.row_factory = sqlite3.Row
            initialize(jobs)
            rows = jobs.execute("""SELECT j.*,m.data AS metadata FROM jobs j LEFT JOIN job_metadata m
                                  ON j.company=m.company AND j.id=m.id WHERE j.active=1 ORDER BY j.company,j.title""").fetchall()
            health = jobs.execute("SELECT * FROM health ORDER BY company").fetchall()
            counts = dict(jobs.execute("SELECT company, count(*) FROM jobs WHERE active=1 GROUP BY company").fetchall())
            stale = stale_sources(jobs)
        from core.matching import rank_jobs, eligibility, needs_academic_review
        feedback = feedback_for(g.db, session.get("owner"))
        has_profile = any(fields.get(key) for key in ("year", "roles", "skills", "locations", "study_year", "college_tier", "college", "degree", "projects"))
        cutoff = datetime.now(PILOT_TZ).date()
        failed_sources = {source["company"] for source in health if source["error"]} | stale
        candidates = rows
        if personalized:
            candidates = [job for job in rows if job["company"] not in failed_sources
                          and feedback.get((job["company"], job["id"])) != "dismissed"
                          and (deadline_for(job["description"]) or cutoff) >= cutoff] if has_profile else []
        source_filter = request.args.get("source","")
        job_filter = request.args.get("type","")
        workplace_filter = request.args.get("workplace","")
        if source_filter:
            candidates = [j for j in candidates if j["company"]==source_filter]
        if job_filter == "internship":
            candidates = [j for j in candidates if re.search(r"\bintern(?:ship)?\b",j["title"],re.I)]
        if workplace_filter:
            candidates = [j for j in candidates if (json.loads(j["metadata"] or "{}").get("workplace") or "").casefold()==workplace_filter]
        results = rank_jobs(candidates, fields, query, personalized and has_profile,
                            bucket={"review":"review","excluded":"excluded"}.get(mode,"recommended"),
                            vector_path=jobpath,owner=session.get("owner"),profile_path=dbpath)
        from pilot.integrations import personal_notices
        notices = personal_notices(g.db, session.get("owner"), fields, query, mode, source_filter, job_filter, workplace_filter)
        total_pages = max(1, (len(results) + 24) // 25)
        page = min(total_pages, max(1, request.args.get("page", 1, type=int)))
        if private_api:
            from core.matching import requirement_evidence
            items = []
            for job, skills, _ in results[(page-1)*25:page*25]:
                conflicts, notes = eligibility(job, fields)
                items.append(dict(company=job["company"], title=job["title"], location=job["location"],
                    detail=url_for("job_detail",company=job["company"],job_id=job["id"]),
                    skills=skills, requirements=requirement_evidence(job, conflicts, notes)))
            return dict(confirmed=bool(profile and profile["confirmed"]),items=items,
                        total=len(results),page=page,pages=total_pages,mode=mode)
        return render_template("openings.html", results=results[(page-1)*25:page*25],
                               total=len(results), available=len(rows), health=health,
                               query=query, personalized=personalized, page=page, terms=terms,
                               eligibility=eligibility, fields=fields, counts=counts,
                               failed_sources=failed_sources,
                               total_pages=total_pages, feedback=feedback, deadline_for=deadline_for,
                               has_profile=has_profile, needs_academic_review=needs_academic_review,mode=mode,
                               notices=notices, filters={"source":source_filter,"type":job_filter,"workplace":workplace_filter})

    @app.get("/job/<company>/<job_id>")
    def job_detail(company,job_id):
        from pilot.career import initialize
        from core.matching import eligibility, needs_academic_review, requirement_evidence
        from pilot.phase4 import deadline_details
        with closing(sqlite3.connect(jobpath)) as jobs:
            initialize(jobs)
            jobs.row_factory=sqlite3.Row
            job=jobs.execute("""SELECT j.*,m.data AS metadata,s.last_success,h.error AS source_error
              FROM jobs j LEFT JOIN job_metadata m ON m.company=j.company AND m.id=j.id
              LEFT JOIN source_state s ON s.company=j.company LEFT JOIN health h ON h.company=j.company
              WHERE j.company=? AND j.id=?""",(company,job_id)).fetchone()
        if job is None:
            abort(404)
        profile=g.db.execute("SELECT fields,confirmed FROM profiles WHERE owner=?",(session.get("owner"),)).fetchone()
        fields=json.loads(profile["fields"]) if profile and profile["confirmed"] else {}
        conflicts,notes=eligibility(job,fields)
        from core.resume_profile import TECH
        from pilot.job_description import description_points
        points=description_points(job["description"])
        profile_evidence=" ".join(fields.get(key,"") for key in ("skills","projects","experience"))
        skill_evidence=[]
        for skill in TECH:
            pattern=r"(?<!\w)"+re.escape(skill)+r"(?!\w)"
            excerpt=next((point for point in points if re.search(pattern,point,re.I)),None)
            if excerpt:
                skill_evidence.append((skill,bool(re.search(pattern,profile_evidence,re.I)),excerpt))
        reminder=g.db.execute("SELECT due FROM job_reminders WHERE owner=? AND company=? AND job_id=?",
                              (session.get("owner"),company,job_id)).fetchone()
        deadline=deadline_details(job["description"])
        return render_template("job_detail.html",job=job,metadata=json.loads(job["metadata"] or "{}"),
                               conflicts=conflicts,notes=notes,review=needs_academic_review(notes),
                               deadline=deadline["date"] if deadline else None,deadline_evidence=deadline,
                               reminder=reminder[0] if reminder else None,skill_evidence=skill_evidence,
                               requirement_evidence=requirement_evidence(job,conflicts,notes))

    @app.get("/sources")
    def sources():
        if not g.operator:
            return render_template("provenance.html")
        from pilot.career import SOURCES, initialize, stale_sources
        import os
        health, counts = feed_summary()
        with closing(sqlite3.connect(jobpath)) as jobs:
            initialize(jobs)
            boards = dict(SOURCES)
            for company, kind, url in jobs.execute("SELECT company,kind,url FROM discovered_sources"):
                boards.setdefault(company, (kind, url))
            source_states = dict(jobs.execute("SELECT company,last_success FROM source_state"))
            task_states = dict(jobs.execute("SELECT company,state FROM source_tasks"))
            stale = stale_sources(jobs)
        suggestions_table = g.db.execute("SELECT 1 FROM sqlite_master WHERE name='board_suggestions'").fetchone()
        suggested = [row[0] for row in g.db.execute("SELECT url FROM board_suggestions ORDER BY url LIMIT 100")] if suggestions_table else []
        return render_template("sources.html", suggested=suggested, health={source["company"]: source for source in health},
                               counts=counts, boards=boards, available=sum(counts.values()),source_states=source_states,task_states=task_states,stale=stale,
                               search_provider=("Tavily" if os.environ.get("TAVILY_API_KEY") else
                                                "Brave" if os.environ.get("BRAVE_SEARCH_API_KEY") else "Browser search"))

    @app.post("/openings/refresh")
    def refresh_openings():
        if not g.operator:
            abort(403)
        from pilot.career import enqueue_refresh
        enqueue_refresh(jobpath)
        return redirect(url_for("openings"))

    @app.route("/discover", methods=["GET","POST"])
    def discover_web():
        from pilot.web_discovery import discover, board_source
        import os
        query = request.values.get("q", "").strip()[:200]
        results, message = [], ""
        provider = "Tavily" if os.environ.get("TAVILY_API_KEY") else "Brave" if os.environ.get("BRAVE_SEARCH_API_KEY") else None
        if query and provider and session.get("owner") and request.method == "POST":
            try:
                from pilot.release_limits import reserve_search
                if reserve_search(g.db, session["owner"]):
                    results = discover(query)
                else:
                    message = "Search allowance reached for today. You can still browse employer listings."
            except Exception:
                message = "Web search is temporarily unavailable. Use the browser search link."
        return render_template("discover.html", query=query, results=results, message=message,
                               board_source=board_source, provider=provider)

    @app.post("/discover/import")
    def import_board():
        if "owner" not in session:
            abort(403)
        from pilot.career import SOURCES, initialize, enqueue_refresh
        from pilot.web_discovery import board_source
        from datetime import datetime, timezone
        source = board_source(request.form.get("url", ""))
        if source is None:
            abort(400)
        slug, kind, url = source
        if not g.operator:
            with g.db:
                g.db.execute("CREATE TABLE IF NOT EXISTS board_suggestions(url TEXT PRIMARY KEY)")
                g.db.execute("INSERT OR IGNORE INTO board_suggestions VALUES(?)", (request.form["url"].strip(),))
            return render_template("discover.html", query="", results=[], provider=None, board_source=board_source, message="Employer board suggested for review.")
        company = next((name for name, entry in SOURCES.items() if entry[1].casefold() == url.casefold()), slug)
        with closing(sqlite3.connect(jobpath)) as jobs:
            initialize(jobs)
            existing = jobs.execute("SELECT company FROM discovered_sources WHERE lower(url)=lower(?)", (url,)).fetchone()
            if existing:
                company = existing[0]
            elif company not in SOURCES:
                company = f"{kind}: {slug.casefold()}"
            with jobs:
                if company not in SOURCES:
                    jobs.execute("INSERT OR IGNORE INTO discovered_sources VALUES(?,?,?)", (company, kind, url))
        with g.db:
            if g.db.execute("SELECT 1 FROM sqlite_master WHERE name='board_suggestions'").fetchone():
                g.db.execute("DELETE FROM board_suggestions WHERE url=?", (request.form["url"].strip(),))
        enqueue_refresh(jobpath, [company])
        return redirect(url_for("sources"))

    @app.post("/logout")
    def logout():
        from pilot.gmail_integration import disconnect
        disconnect(forget=False)
        session.clear()
        return redirect(url_for("account"))

    @app.route("/profile", methods=["GET", "POST"])
    def profile():
        owner = session["owner"]
        row = g.db.execute("SELECT * FROM profiles WHERE owner=?", (owner,)).fetchone()
        if row is None:
            session.clear()
            return redirect(url_for("account"))
        fields = json.loads(row["fields"])
        pending = g.db.execute("SELECT evidence FROM resume_pending WHERE owner=?",(owner,)).fetchone()
        evidence = pending["evidence"] if pending else row["evidence"]
        proposed = suggestions(evidence) if pending or not row["confirmed"] else {}
        message = ""
        if request.method == "POST":
            if request.form.get("action") == "upload":
                upload = request.files.get("cv")
                try:
                    if not upload or not upload.filename:
                        raise ValueError("Missing file")
                    data = upload.read(LIMIT + 1)
                    if len(data) > LIMIT:
                        raise ValueError("File too large")
                    if not EXTRACT_SLOTS.acquire(blocking=False):
                        return "Resume processing is busy.",503,{"Retry-After":"5"}
                    try:
                        parsed = subprocess.run([sys.executable,"-m","pilot.profile_app","--extract","resume"+Path(upload.filename).suffix.lower()],input=data,capture_output=True,timeout=20,check=True,cwd=str(ROOT),preexec_fn=limit_child if sys.platform != "win32" else None)
                    finally:
                        EXTRACT_SLOTS.release()
                    evidence = parsed.stdout.decode("utf-8")
                except Exception:
                    message = "Use a readable TXT, DOCX, or text PDF under 2 MB. PDFs support up to 20 pages."
                else:
                    with g.db:
                        g.db.execute("INSERT OR REPLACE INTO resume_pending VALUES(?,?)",(owner,evidence))
                    return redirect(url_for("profile"))
            else:
                accepted = set(request.form.getlist("use_suggestion"))
                fields = {key: proposed[key] if key in accepted and key in proposed
                          else request.form.get(key, fields.get(key, "")).strip() for key in FIELDS}
                if not fields["name"]:
                    message = "Enter your name before confirming your profile."
                elif fields["year"] and not re.fullmatch(r"(19|20)\d{2}", fields["year"]):
                    message = "Enter a four-digit graduation year."
                elif any(fields[key] not in options for key, options in CHOICES.items()):
                    message = "Choose a listed study year and college tier."
                elif fields["graduation_month"] and fields["graduation_month"] not in [str(i) for i in range(1,13)]:
                    message = "Enter a graduation month from 1 to 12."
                elif fields["cgpa"] and (not re.fullmatch(r"\d+(?:\.\d+)?",fields["cgpa"]) or not 0<=float(fields["cgpa"])<=10):
                    message = "Enter a CGPA between 0 and 10."
                elif fields["backlogs"] and not fields["backlogs"].isdigit():
                    message = "Enter the number of active backlogs."
                elif fields["experience_years"] and not re.fullmatch(r"\d+(?:\.\d+)?",fields["experience_years"]):
                    message = "Enter numeric completed experience."
                elif fields["study_year"] == "graduated" and fields["year"] and int(fields["year"]) > datetime.now().year:
                    message = "An already graduated student cannot have a future graduation year."
                elif any(len(v) > (100000 if k in MULTILINE else 4000) for k, v in fields.items()):
                    message = "A profile field is too long. Shorten the entry before saving."
                else:
                    with g.db:
                        provenance = {}
                        for key,value in fields.items():
                            if value:
                                offset = evidence.casefold().find(value.casefold())
                                provenance[key] = {"origin":"resume" if offset>=0 else "student_confirmed",
                                                   "offset":offset if offset>=0 else None,"text":value}
                        revision=g.db.execute("INSERT INTO profile_revisions(owner,fields,evidence,provenance,created) VALUES(?,?,?,?,?)",
                                     (owner,json.dumps(fields),evidence,"{}",datetime.now().isoformat())).lastrowid
                        for key,entry in provenance.items():
                            entry["evidence_id"]=f"p{revision}:{key}"
                        g.db.execute("UPDATE profile_revisions SET provenance=? WHERE id=?",(json.dumps(provenance),revision))
                        g.db.execute("UPDATE profiles SET fields=?, evidence=?, confirmed=1 WHERE owner=?",
                                     (json.dumps(fields),evidence, owner))
                        g.db.execute("DELETE FROM resume_pending WHERE owner=?",(owner,))
                    return redirect(url_for("profile"))
        return render_template("profile.html", groups=GROUPS, multiline=MULTILINE, choices=CHOICES,
                               proposed=proposed, fields=fields, row=row, evidence=evidence,pending=bool(pending),message=message)

    from pilot.phase4 import register_phase4
    from pilot.job_description import description_points, highlights
    app.add_template_filter(description_points, "description_points")
    app.add_template_filter(highlights, "highlights")
    register_phase4(app, dbpath, jobpath)
    from pilot.applications import register_applications
    register_applications(app, dbpath, jobpath)
    from pilot.integrations import register_integrations
    register_integrations(app, dbpath)
    from pilot.gmail_integration import register_gmail
    register_gmail(app, dbpath)
    from pilot.coach import register_coach
    register_coach(app, dbpath, jobpath)
    from pilot.calendar_view import register_calendar
    register_calendar(app)
    from pilot.google_login import register_google
    register_google(app)
    from core.privacy import register_privacy
    register_privacy(app)
    return app


if __name__ == "__main__":
    import os
    import sys
    from getpass import getpass
    if len(sys.argv) == 3 and sys.argv[1] == "--extract":
        try:
            sys.stdout.buffer.write(extract(sys.argv[2], sys.stdin.buffer.read(LIMIT+1)).encode("utf-8"))
        except Exception:
            sys.exit(1)
        sys.exit(0)
    if "--search" in sys.argv and not os.environ.get("TAVILY_API_KEY"):
        key = getpass("Tavily API key: ").strip()
        if key:
            os.environ["TAVILY_API_KEY"] = key
    create_app().run(host="127.0.0.1", port=5050)
