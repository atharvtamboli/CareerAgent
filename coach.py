"""Job-specific practice based on the posting and confirmed student evidence."""
import json
import re
import sqlite3
import hashlib
from datetime import date, timedelta
from contextlib import closing
from flask import abort, g, redirect, render_template, request, session, url_for
from job_description import description_points, highlights
from core.matching import eligibility
from core.resume_profile import TECH
from learning_resources import RESOURCES
from ai_gateway import enabled as ai_enabled, coach_response


def skill_evidence(job, fields):
    rows = []
    for skill in TECH:
        pattern = r'(?<!\w)' + re.escape(skill) + r'(?!\w)'
        excerpt = next((p for p in description_points(job['description']) if re.search(pattern,p,re.I)), None)
        if not excerpt:
            continue
        evidence = next((fields[k] for k in ('projects','experience') if re.search(pattern,fields.get(k,''),re.I)), '')
        stated = re.search(pattern,fields.get('skills',''),re.I)
        priority='preferred' if re.search(r'\b(?:preferred|nice to have|bonus|desirable)\b',excerpt,re.I) else 'required' if re.search(r'\b(?:required|must|minimum|essential)\b',excerpt,re.I) else 'mentioned'
        rows.append(dict(skill=skill, excerpt=excerpt, evidence=evidence, priority=priority,state='partial' if evidence or stated else 'unverified'))
    return sorted(rows,key=lambda row: {'required':0,'mentioned':1,'preferred':2}[row['priority']])


def register_coach(app, dbpath, jobpath):
    with closing(sqlite3.connect(dbpath)) as db:
        db.executescript('''CREATE TABLE IF NOT EXISTS learning_plans(id INTEGER PRIMARY KEY, owner INTEGER NOT NULL,
            company TEXT, job_id TEXT, revision TEXT, title TEXT, hours INTEGER, created TEXT,
            UNIQUE(owner,company,job_id,revision));
            CREATE TABLE IF NOT EXISTS learning_tasks(id INTEGER PRIMARY KEY, plan INTEGER NOT NULL,
            skill TEXT, objective TEXT, due TEXT, completed INTEGER DEFAULT 0, notes TEXT DEFAULT '');
            CREATE INDEX IF NOT EXISTS learning_tasks_plan ON learning_tasks(plan);''')

    @app.get("/api/v1/me/learning-plans")
    def learning_plans():
        owner = session.get("owner")
        if not owner:
            abort(401)
        cursor = request.args.get("before")
        if cursor is not None and (not re.fullmatch(r"[1-9][0-9]{0,18}", cursor)
                                   or int(cursor) > 2**63 - 1):
            abort(422)
        rows = g.db.execute("""
            WITH page AS (
                SELECT id,title,company,job_id,hours FROM learning_plans
                WHERE owner=? AND (? IS NULL OR id < ?) ORDER BY id DESC LIMIT 26
            )
            SELECT p.*, count(t.id) AS total,
                count(CASE WHEN t.completed=1 THEN 1 END) AS completed,
                min(CASE WHEN t.completed=0 THEN nullif(t.due,'') END) AS next_due
            FROM page p LEFT JOIN learning_tasks t ON t.plan=p.id
            GROUP BY p.id ORDER BY p.id DESC
        """, (owner, int(cursor) if cursor else None, int(cursor) if cursor else None)).fetchall()
        items = [dict(title=row["title"],company=row["company"],hours=row["hours"],
                      total=row["total"],completed=row["completed"],next_due=row["next_due"],
                      detail=url_for("coach",company=row["company"],job_id=row["job_id"],plan=row["id"]))
                 for row in rows[:25]]
        return dict(items=items,next_cursor=str(rows[24]["id"]) if len(rows)>25 else None)

    @app.route("/coach", methods=['GET','POST'])
    def coach():
        if not session.get("owner"):
            return redirect(url_for("account"))
        with closing(sqlite3.connect(jobpath)) as jobs:
            jobs.row_factory = sqlite3.Row
            job = jobs.execute("SELECT * FROM jobs WHERE company=? AND id=?",
                               (request.args.get("company"),request.args.get("job_id"))).fetchone()
        profile = g.db.execute("SELECT fields,confirmed FROM profiles WHERE owner=?", (session["owner"],)).fetchone()
        fields = json.loads(profile["fields"]) if profile and profile["confirmed"] else {}
        points = highlights(description_points(job["description"])) if job else []
        conflicts, notes = eligibility(job, fields) if job else ([], [])
        skills = [skill for skill in TECH if job and re.search(r"(?<!\w)"+re.escape(skill)+r"(?!\w)",job["description"],re.I)]
        evidence = " ".join(fields.get(key,"") for key in ("skills","projects","experience"))
        covered = [skill for skill in skills if re.search(r"(?<!\w)"+re.escape(skill)+r"(?!\w)",evidence,re.I)]
        gaps = [skill for skill in skills if skill not in covered]
        evidence_rows = skill_evidence(job, fields) if job else []
        revision = hashlib.sha256(json.dumps([job['description'],fields],sort_keys=True).encode()).hexdigest() if job else ''
        owner = session['owner']
        plan = g.db.execute('SELECT * FROM learning_plans WHERE owner=? AND company=? AND job_id=? AND revision=?',
                            (owner,job['company'],job['id'],revision)).fetchone() if job else None
        selected = request.args.get('plan',type=int)
        if selected is not None:
            plan = g.db.execute('SELECT * FROM learning_plans WHERE id=? AND owner=?',(selected,owner)).fetchone()
            if not plan or not job or (plan['company'],plan['job_id']) != (job['company'],job['id']):
                abort(404)
        generated=None
        ai_error=''
        if request.method == 'POST' and request.form.get('action')=='ask_ai':
            if not job or not fields or request.form.get('consent')!='yes':
                abort(400)
            try:
                generated=coach_response(job,fields,request.form.get('question',''),points)
            except (ValueError,OSError,KeyError,TypeError):
                ai_error='Local AI unavailable. The evidence and practice plan are still available.'
        elif request.method == 'POST':
            if not job or (not fields and request.form.get('action') == 'create'):
                abort(400)
            action = request.form.get('action')
            with g.db:
                if action == 'create':
                    hours = request.form.get('hours',type=int)
                    if hours is None or not 1 <= hours <= 40:
                        abort(400)
                    inserted = g.db.execute('INSERT OR IGNORE INTO learning_plans(owner,company,job_id,revision,title,hours,created) VALUES(?,?,?,?,?,?,?)',
                                            (owner,job['company'],job['id'],revision,job['title'],hours,date.today().isoformat()))
                    if inserted.rowcount:
                        targets = [r['skill'] for r in evidence_rows if r['state'] != 'demonstrated'] or ['Role requirements']
                        for i, skill in enumerate(targets):
                            for j, objective in enumerate((f'Review {skill} fundamentals and write a short explanation.',f'Build a small example using {skill}; record the result and limitations.',f'Practise explaining your {skill} example and answer follow-up questions.')):
                                due = date.today()+timedelta(days=7*((i*3+j)//max(1,hours//2)+1))
                                g.db.execute('INSERT INTO learning_tasks(plan,skill,objective,due) VALUES(?,?,?,?)',(inserted.lastrowid,skill,objective,due.isoformat()))
                elif action == 'task' and plan:
                    notes = request.form.get('notes','')[:4000]
                    if not g.db.execute('UPDATE learning_tasks SET completed=?,notes=? WHERE id=? AND plan=?',(int('completed' in request.form),notes,request.form.get('task_id',type=int),plan['id'])).rowcount:
                        abort(404)
                else:
                    abort(400)
            return redirect(url_for('coach',company=job['company'],job_id=job['id'],plan=selected),code=303)
        tasks = g.db.execute('SELECT * FROM learning_tasks WHERE plan=? ORDER BY id',(plan['id'],)).fetchall() if plan else []
        plans = g.db.execute('SELECT * FROM learning_plans WHERE owner=? ORDER BY id DESC',(owner,)).fetchall()
        return render_template("coach.html", job=job, points=points, fields=fields, checks=conflicts+notes,
                               covered=covered, gaps=gaps,evidence_rows=evidence_rows,plan=plan,tasks=tasks,plans=plans,resources=RESOURCES,ai_available=ai_enabled(),generated=generated,ai_error=ai_error)
