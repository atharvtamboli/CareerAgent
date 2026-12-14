"""Local notification center and opt-in employer-feed worker."""
import argparse
import json
import re
import sqlite3
import time
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from flask import abort, g, redirect, render_template, request, session, url_for

from career import initialize, refresh, has_pending, stale_sources
from core.matching import rank_jobs

ROOT = Path(__file__).resolve().parent
PILOT_TZ = timezone(timedelta(hours=5, minutes=30))
MONTHS = {name[:3].lower(): index for index, name in enumerate(
    "January February March April May June July August September October November December".split(), 1)}
MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
DATE_TEXT = rf"(?:20\d{{2}}-\d{{2}}-\d{{2}}|{MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+20\d{{2}}|\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH},?\s+20\d{{2}}|\d{{1,2}}/\d{{1,2}}/20\d{{2}})"
DEADLINE = re.compile(r"\b(?:application deadline|deadline to apply|last date to apply|apply by|applications? (?:close[sd]?|must be (?:submitted|received) by))"
                      rf"(?:\s+(?:is|on|by|of))*\s*[:–-]?\s*({DATE_TEXT})\b", re.I)


def deadline_details(description):
    dates = {}
    for match in DEADLINE.finditer(description or ""):
        value=match.group(1)
        try:
            if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", value):
                result = date.fromisoformat(value)
            elif "/" in value:
                day,month,year=map(int,value.split("/"))
                if day<=12 and month<=12 and day!=month:
                    continue
                result=date(year,month,day)
            else:
                value = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", value, flags=re.I)
                words = re.findall(r"[a-z]+|\d+", value.lower())
                month, day = (words[0], words[1]) if words[0].isalpha() else (words[1], words[0])
                result = date(int(words[2]), MONTHS[month[:3]], int(day))
        except (KeyError, ValueError):
            continue
        continuation = (description or "")[match.end():match.end()+45]
        time_match = re.match(r"\s*(?:at\s+)?(\d{1,2}:\d{2}\s*(?:am|pm)?)(?:\s*(IST|UTC|GMT))?\b",continuation,re.I)
        dates[result]={"date":result,"evidence":match.group(),"time":time_match[1].strip() if time_match else None,
                       "timezone":time_match[2] if time_match else None}
    return next(iter(dates.values())) if len(dates)==1 else None


def deadline_for(description):
    result=deadline_details(description)
    return result["date"] if result else None


def prepare(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS job_feedback(
            owner INTEGER, company TEXT, job_id TEXT, state TEXT NOT NULL,
            PRIMARY KEY(owner,company,job_id));
        CREATE TABLE IF NOT EXISTS career_alerts(
            owner INTEGER, company TEXT, job_id TEXT, kind TEXT, marker TEXT,
            title TEXT NOT NULL, url TEXT NOT NULL, created TEXT NOT NULL,
            PRIMARY KEY(owner,company,job_id,kind,marker));
        CREATE INDEX IF NOT EXISTS alerts_owner_created ON career_alerts(owner,created);
        CREATE TABLE IF NOT EXISTS job_reminders(owner INTEGER, company TEXT, job_id TEXT, due TEXT,
            PRIMARY KEY(owner,company,job_id));
        CREATE TABLE IF NOT EXISTS alert_reads(owner INTEGER, company TEXT, job_id TEXT, kind TEXT, marker TEXT,
            PRIMARY KEY(owner,company,job_id,kind,marker));
        CREATE TABLE IF NOT EXISTS alert_preferences(owner INTEGER PRIMARY KEY, matches INTEGER NOT NULL DEFAULT 1,
            deadlines INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS worker_status(
            id INTEGER PRIMARY KEY, started TEXT, finished TEXT, message TEXT, lease_until REAL);
    """)


def feedback_for(db, owner):
    if owner is None:
        return {}
    return {(c, j): state for c, j, state in db.execute(
        "SELECT company,job_id,state FROM job_feedback WHERE owner=?", (owner,))}


def snapshot(jobpath):
    with closing(sqlite3.connect(jobpath)) as jobs:
        jobs.row_factory = sqlite3.Row
        initialize(jobs)
        rows = jobs.execute("SELECT * FROM jobs").fetchall()
        failed = {row[0] for row in jobs.execute("SELECT company FROM health WHERE error IS NOT NULL")} | stale_sources(jobs)
    return {(row["company"], row["id"]): row for row in rows}, failed


def qualifies_now(job, failed, today):
    due = deadline_for(job["description"])
    return job["active"] and job["company"] not in failed and (due is None or due >= today)


def record_alert(db, owner, job, kind, marker, now):
    db.execute("INSERT OR IGNORE INTO career_alerts VALUES(?,?,?,?,?,?,?,?)",
               (owner, job["company"], job["id"], kind, marker, job["title"], job["url"], now.isoformat()))


def build_alerts(db, jobs, failed, now, jobpath=None, profilepath=None):
    """Build notifications from the healthy active snapshot, once per posting or deadline."""
    today = now.astimezone(PILOT_TZ).date()
    active = [job for job in jobs.values() if qualifies_now(job, failed, today)]
    for owner, raw, confirmed in db.execute("SELECT owner,fields,confirmed FROM profiles"):
        feedback = feedback_for(db, owner)
        fields = json.loads(raw)
        matches = set()
        if confirmed and (fields.get("roles", "").strip() or fields.get("skills", "").strip()):
            rows = [job for job in active if feedback.get((job["company"], job["id"])) != "dismissed"]
            for job, _, _ in rank_jobs(rows, fields, "", True,use_semantics=bool(jobpath),
                                       vector_path=jobpath,profile_path=profilepath,owner=owner):
                matches.add((job["company"], job["id"]))
                record_alert(db, owner, job, "match", "", now)
        for job in active:
            key = (job["company"], job["id"])
            if key not in matches and feedback.get(key) != "saved":
                continue
            due = deadline_for(job["description"])
            if due and 0 <= (due - today).days <= 3:
                record_alert(db, owner, job, "deadline", due.isoformat(), now)


def run_cycle(profilepath, jobpath, *, pull=refresh, clock=None):
    current = clock or (lambda: datetime.now(timezone.utc))
    now = current()
    started = now.isoformat()
    with closing(sqlite3.connect(profilepath, timeout=20)) as db:
        prepare(db)
        with db:
            db.execute("INSERT OR IGNORE INTO worker_status(id) VALUES(1)")
            acquired = db.execute("""UPDATE worker_status SET started=?,finished=NULL,message=?,lease_until=?
                WHERE id=1 AND (lease_until IS NULL OR lease_until<=?)""",
                (started, "Refreshing employer feeds", now.timestamp()+3600, now.timestamp())).rowcount
        if not acquired:
            return False
        try:
            partial = pull(jobpath)
            jobs, failed = snapshot(jobpath)
            completed = current()
            with db:
                message = "Completed with employer feed failures" if partial or failed else "Completed"
                owned = db.execute("""UPDATE worker_status SET finished=?,message=?,lease_until=NULL
                    WHERE id=1 AND started=? AND lease_until>?""",
                    (completed.isoformat(), message, started, completed.timestamp())).rowcount
                if not owned:
                    return False
                build_alerts(db, jobs, failed, completed,jobpath,profilepath)
                if "expires" in {row[1] for row in db.execute("PRAGMA table_info(import_preview)")}:
                    db.execute("DELETE FROM import_preview WHERE expires<=?", (completed.timestamp(),))
        except Exception as error:
            with db:
                db.execute("""UPDATE worker_status SET finished=?,message=?,lease_until=NULL
                    WHERE id=1 AND started=?""",
                    (current().isoformat(), "Run failed (" + type(error).__name__ + ")", started))
            raise
    return True


def register_phase4(app, profilepath, jobpath):
    with closing(sqlite3.connect(profilepath)) as db:
        prepare(db)

    @app.post("/opportunities/reminder")
    def set_reminder():
        owner=session.get("owner")
        if not owner:
            abort(403)
        company,job_id=request.form.get("company"),request.form.get("job_id")
        with closing(sqlite3.connect(jobpath)) as db:
            if not db.execute("SELECT 1 FROM jobs WHERE company=? AND id=?",(company,job_id)).fetchone():
                abort(404)
        due=request.form.get("due","")
        try:
            if due and date.fromisoformat(due)<datetime.now(PILOT_TZ).date():
                abort(400)
        except ValueError:
            abort(400)
        with g.db:
            if due:
                g.db.execute("INSERT OR REPLACE INTO job_reminders VALUES(?,?,?,?)",(owner,company,job_id,due))
            else:
                g.db.execute("DELETE FROM job_reminders WHERE owner=? AND company=? AND job_id=?",(owner,company,job_id))
        return redirect(url_for("job_detail",company=company,job_id=job_id))

    @app.post("/opportunities/feedback")
    def job_feedback():
        owner = session.get("owner")
        if not owner:
            abort(403)
        company, job_id = request.form.get("company"), request.form.get("job_id")
        state = request.form.get("state")
        if state not in {"saved", "dismissed", "clear"}:
            abort(400)
        with g.db:
            if state == "clear":
                g.db.execute("DELETE FROM job_feedback WHERE owner=? AND company=? AND job_id=?",
                             (owner, company, job_id))
            else:
                with closing(sqlite3.connect(jobpath)) as jobs:
                    job = jobs.execute("SELECT 1 FROM jobs WHERE company=? AND id=?", (company, job_id)).fetchone()
                if job is None:
                    abort(404)
                g.db.execute("INSERT OR REPLACE INTO job_feedback VALUES(?,?,?,?)", (owner, company, job_id, state))
        if request.form.get("return_view") == "openings":
            mode = request.form.get("mode")
            params = {"mode": mode} if mode in {"profile", "review", "excluded", "all"} else {}
            if request.form.get("q"):
                params["q"] = request.form["q"][:200]
            page = request.form.get("page", type=int)
            if page and page > 1:
                params["page"] = page
            return redirect(url_for("openings", **params), code=303)
        return redirect(url_for("alerts"), code=303)

    @app.post("/alerts/preferences")
    def alert_preferences():
        if not session.get('owner'):
            abort(403)
        with g.db:
            g.db.execute('INSERT OR REPLACE INTO alert_preferences VALUES(?,?,?)',
                         (session['owner'], int('matches' in request.form), int('deadlines' in request.form)))
        return redirect(url_for('alerts'), code=303)

    @app.post('/alerts/read')
    def read_alerts():
        if not session.get('owner'):
            abort(403)
        with g.db:
            g.db.execute('INSERT OR IGNORE INTO alert_reads SELECT owner,company,job_id,kind,marker FROM career_alerts WHERE owner=?', (session['owner'],))
        return redirect(url_for('alerts'), code=303)

    @app.get('/home', endpoint='home')
    @app.get("/alerts")
    def alerts():
        owner = session.get("owner")
        if not owner:
            return redirect(url_for("account"))
        jobs, failed = snapshot(jobpath)
        feedback = feedback_for(g.db, owner)
        saved, dismissed = [], []
        for key, state in feedback.items():
            if key in jobs:
                (saved if state == "saved" else dismissed).append(jobs[key])
        today = datetime.now(PILOT_TZ).date()
        digest, deadlines = [], []
        day_start = datetime.combine(today, datetime.min.time(), PILOT_TZ).astimezone(timezone.utc).isoformat()
        inbox = g.db.execute("""SELECT * FROM career_alerts WHERE owner=?
                AND ((kind='match' AND created>=?) OR (kind='deadline' AND marker>=?))
                ORDER BY marker,created DESC,company,title""", (owner, day_start, today.isoformat())).fetchall()
        candidate_keys = {(row["company"], row["job_id"]) for row in inbox}
        candidates = [jobs[key] for key in candidate_keys if key in jobs and qualifies_now(jobs[key], failed, today)]
        profile = g.db.execute("SELECT fields,confirmed FROM profiles WHERE owner=?", (owner,)).fetchone()
        fields = json.loads(profile["fields"]) if profile and profile["confirmed"] else {}
        matches = set()
        if fields.get("roles", "").strip() or fields.get("skills", "").strip():
            matches = {(job["company"], job["id"]) for job, _, _ in
                       rank_jobs(candidates, fields, "", True,vector_path=jobpath,profile_path=profilepath,owner=owner)}
        for row in inbox:
            key = (row["company"], row["job_id"])
            job = jobs.get(key)
            if feedback.get(key) == "dismissed" or job is None or not qualifies_now(job, failed, today):
                continue
            if row["kind"] == "deadline":
                if (key in matches or feedback.get(key) == "saved") and str(deadline_for(job["description"])) == row["marker"]:
                    deadlines.append(dict(row, saved=feedback.get(key) == "saved"))
            elif key in matches:
                digest.append(row)
        imported_due = []
        for raw, in g.db.execute("SELECT data FROM private_opportunities WHERE owner=?", (owner,)):
            notice = json.loads(raw)
            if notice["deadline"] and today.isoformat() <= notice["deadline"] <= (today+timedelta(days=3)).isoformat():
                imported_due.append(notice)
        manual_due=[]
        for company,job_id,due in g.db.execute("SELECT company,job_id,due FROM job_reminders WHERE owner=? AND due BETWEEN ? AND ?",
                 (owner,today.isoformat(),(today+timedelta(days=3)).isoformat())):
            job=jobs.get((company,job_id))
            if job:
                manual_due.append({"company":company,"title":job["title"],"deadline":due,"url":job["url"]})
        prefs = g.db.execute('SELECT matches,deadlines FROM alert_preferences WHERE owner=?', (owner,)).fetchone() or (1,1)
        if not prefs[0]:
            digest = []
        if not prefs[1]:
            deadlines = []
        read = {tuple(row) for row in g.db.execute('SELECT company,job_id,kind,marker FROM alert_reads WHERE owner=?', (owner,))}
        unread = sum((row['company'],row['job_id'],row['kind'],row['marker']) not in read for row in digest + deadlines)
        applications = g.db.execute("SELECT a.id,a.title,a.company,a.status,f.due,f.next_action FROM applications a LEFT JOIN application_followups f ON f.application=a.id WHERE a.owner=? AND a.status NOT IN ('Rejected','Withdrawn') ORDER BY CASE WHEN f.due IS NULL OR f.due='' THEN 1 ELSE 0 END,f.due,a.id DESC LIMIT 10", (owner,)).fetchall()
        return render_template("alerts.html", saved=saved, dismissed=dismissed, failed=failed, imported_due=imported_due,
                               prefs=prefs, unread=unread, applications=applications, fields=fields, confirmed=bool(profile and profile['confirmed']),
                               manual_due=manual_due,digest=digest, deadlines=deadlines, today=today, worker=g.db.execute(
                                   "SELECT * FROM worker_status WHERE id=1").fetchone())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Refresh employer feeds and create student notifications locally.")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--watch", action="store_true", help="Refresh now and repeat while this process runs.")
    modes.add_argument("--once", action="store_true", help="Refresh and generate notifications once.")
    parser.add_argument("--interval-minutes", type=int, default=60)
    args = parser.parse_args()
    if args.interval_minutes < 15:
        parser.error("Use an interval of at least 15 minutes.")
    from profile_app import create_app
    create_app()
    next_refresh = 0
    while True:
        try:
            from retrieval import index_profiles
            changed_profiles=index_profiles(ROOT / "profiles.sqlite")
            due = time.time() >= next_refresh
            if due or changed_profiles or has_pending(ROOT / "career.sqlite"):
                def collect(path):
                    from retrieval import index_vectors
                    partial=refresh(path,enqueue=due)
                    print("New public vectors:",index_vectors(path),flush=True)
                    return partial
                ran = run_cycle(ROOT / "profiles.sqlite", ROOT / "career.sqlite",
                                pull=collect)
                print("Cycle finished." if ran else "Another refresh is running.", flush=True)
                if due and ran:
                    next_refresh = time.time() + args.interval_minutes * 60
        except Exception as error:
            print(f"Refresh failed ({type(error).__name__}). See the notification center.", flush=True)
            if args.once:
                raise SystemExit(1)
        if args.once:
            break
        time.sleep(5)
