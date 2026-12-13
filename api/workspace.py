"""Private PostgreSQL API. Sessions carry opaque tokens only."""

import hashlib
import io
import json
import os
import secrets
import subprocess
import sys
from datetime import datetime, timezone, date
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from docx import Document
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    UploadFile,
    Form,
)
from pydantic import BaseModel, ConfigDict, Field
from psycopg import sql
from werkzeug.security import generate_password_hash, check_password_hash

from applications import make_kit
from integrations import parse_import
from core.matching import rank_jobs, eligibility, requirement_evidence
from core.privacy import OWNER_TABLES, CHILDREN
from core.resume_profile import FIELDS
from api.extraction import review, Review

router = APIRouter(prefix="/api/v1")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def identifier():
    return secrets.randbelow(2**52) + 1


def database(request: Request):
    if not getattr(request.app.state, "pool", None):
        raise HTTPException(503, "Workspace offline")
    with request.app.state.pool.connection() as db:
        yield db


def throttle(request, kind, identity=""):
    """Bound attempts per client address and, when given, per target identity.

    The address is whatever uvicorn reports. Behind a proxy set FORWARDED_ALLOW_IPS
    to that proxy so the real client address is used; otherwise every caller shares
    one bucket. The identity bucket keeps brute force bounded even then.
    """
    host = request.client.host if request.client else "unknown"
    keys = [digest(kind + ":ip:" + host)]
    if identity:
        keys.append(digest(kind + ":id:" + identity))
    with request.app.state.limits.connection() as db:
        db.execute("DELETE FROM rate_limits WHERE expires<now()")
        attempts = [
            db.execute(
                """INSERT INTO rate_limits VALUES(%s,1,now()+interval '1 minute')
                ON CONFLICT(bucket) DO UPDATE SET attempts=rate_limits.attempts+1 RETURNING attempts""",
                (key,),
            ).fetchone()["attempts"]
            for key in keys
        ]
    if max(attempts) > 15:
        raise HTTPException(429, "Try again in a minute")


def owner(request: Request, db=Depends(database)):
    row = db.execute(
        "SELECT owner FROM sessions WHERE digest=%s AND expires>now()",
        (digest(request.cookies.get("career", "")),),
    ).fetchone()
    if not row:
        raise HTTPException(401, "Sign in")
    return row["owner"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=10000)


class Credentials(Input):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=12, max_length=256)


@router.post("/auth/{action}")
def auth(
    action: Literal["register", "login"],
    body: Credentials,
    request: Request,
    response: Response,
    db=Depends(database),
):
    email = body.email.casefold()
    throttle(request, "auth", email)

    if action == "register":
        uid = identifier()
        if not db.execute(
            "INSERT INTO accounts VALUES(%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id",
            (uid, email, generate_password_hash(body.password)),
        ).fetchone():
            raise HTTPException(409, "Unable to register")
        db.execute("INSERT INTO profiles(owner,fields) VALUES(%s,'{}')", (uid,))
    else:
        account = db.execute(
            "SELECT * FROM accounts WHERE email=%s", (email,)
        ).fetchone()
        if not account or not check_password_hash(
            account["password"] or "", body.password
        ):
            raise HTTPException(401, "Invalid credentials")
        uid = account["id"]
    issue_session(request, response, db, uid)
    return {"email": email}


def issue_session(request, response, db, uid):
    token = secrets.token_urlsafe(40)
    db.execute(
        "DELETE FROM sessions WHERE expires<now() OR digest=%s",
        (digest(request.cookies.get("career", "")),),
    )
    db.execute(
        "INSERT INTO sessions VALUES(%s,%s,now()+interval '8 hours')",
        (digest(token), uid),
    )
    response.set_cookie(
        "career",
        token,
        secure=os.getenv("CAREER_ENV") == "production",
        httponly=True,
        samesite="lax",
        max_age=28800,
    )


@router.post("/logout")
def logout(request: Request, response: Response, db=Depends(database)):
    db.execute(
        "DELETE FROM sessions WHERE digest=%s",
        (digest(request.cookies.get("career", "")),),
    )
    response.delete_cookie("career")
    return {"signed_out": True}


@router.get("/me/profile")
def profile(uid=Depends(owner), db=Depends(database)):
    row = db.execute("SELECT * FROM profiles WHERE owner=%s", (uid,)).fetchone()
    return dict(
        fields=json.loads(row["fields"]),
        confirmed=bool(row["confirmed"]),
        evidence=row["evidence"],
    )


@router.post("/resumes/review", response_model=Review)
async def review_pdf(request: Request, response: Response, uid=Depends(owner), db=Depends(database)):
    from api.bloom.api.resumes import parse_upload
    from starlette.concurrency import run_in_threadpool
    if request.headers.get("x-resume-consent") != "1":
        raise HTTPException(403, "Consent required")
    throttle(request, "resume")
    result = await parse_upload(request, response)
    draft = await run_in_threadpool(review, result.text)
    await run_in_threadpool(db.execute,"INSERT INTO resume_pending VALUES(%s,%s) ON CONFLICT(owner) DO UPDATE SET evidence=excluded.evidence",(uid,result.text))
    return draft.model_copy(update={"pages_without_text":result.pages_without_text})


@router.post("/me/resume", response_model=Review)
def resume(
    request: Request,
    file: UploadFile,
    consent: bool = Form(),
    uid=Depends(owner),
    db=Depends(database),
):
    if not consent:
        raise HTTPException(403, "Consent required")
    throttle(request, "resume")
    ext = Path(file.filename or "").suffix.lower()
    raw = file.file.read(2097153)
    if len(raw) > 2097152:
        raise HTTPException(413)
    if ext not in {".pdf", ".txt", ".docx"}:
        raise HTTPException(415)
    try:
        evidence = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve().parents[1] / "profile_app.py"),
                "--extract",
                "cv" + ext,
            ],
            input=raw,
            capture_output=True,
            check=True,
            timeout=20,
        ).stdout.decode()
    except subprocess.SubprocessError:
        raise HTTPException(422, "Unable to read resume")
    db.execute(
        "INSERT INTO resume_pending VALUES(%s,%s) ON CONFLICT(owner) DO UPDATE SET evidence=excluded.evidence",
        (uid, evidence),
    )
    return review(evidence)


class Profile(Input):
    fields: dict[str, str] = Field(min_length=1, max_length=40)
    confirm: Literal[True]


@router.put("/me/profile")
def confirm(body: Profile, uid=Depends(owner), db=Depends(database)):
    f = body.fields
    if set(f) - FIELDS.keys() or len(json.dumps(f)) > 120000:
        raise HTTPException(422, "Unknown or oversized profile")
    for k, low, high in [
        ("year", 1950, 2100),
        ("graduation_month", 1, 12),
        ("experience_years", 0, 90),
        ("backlogs", 0, 100),
    ]:
        if f.get(k) and (
            not f[k].isascii()
            or not f[k].isdigit()
            or len(f[k]) > 4
            or not low <= int(f[k]) <= high
        ):
            raise HTTPException(422, "Check " + k)
    draft = db.execute(
        "DELETE FROM resume_pending WHERE owner=%s RETURNING evidence", (uid,)
    ).fetchone()
    evidence = draft["evidence"] if draft else profile(uid, db)["evidence"]
    db.execute(
        "UPDATE profiles SET fields=%s,evidence=%s,confirmed=1 WHERE owner=%s",
        (json.dumps(f), evidence, uid),
    )
    db.execute(
        "INSERT INTO profile_revisions VALUES(%s,%s,%s,%s,'{}',%s)",
        (identifier(), uid, json.dumps(f), evidence, now()),
    )
    return profile(uid, db)


def safe(row):
    try:
        u = urlsplit(row["url"] or "")
        return bool(
            u.scheme == "https" and u.hostname and not u.username and not u.password
        )
    except ValueError:
        return False


def job(db, company, jid):
    row = db.execute(
        "SELECT * FROM catalogue_jobs WHERE active AND company=%s AND id=%s",
        (company, jid),
    ).fetchone()
    if not row or not safe(row):
        raise HTTPException(404)
    row["description"] = row["description"] or ""
    return row


@router.get("/me/job")
@router.get("/me/jobs/{company}/{jid}")
def detail(company: str, jid: str, uid=Depends(owner), db=Depends(database)):
    row = job(db, company, jid)
    return dict(
        job=row,
        requirements=requirement_evidence(
            row, *eligibility(row, profile(uid, db)["fields"])
        ),
    )


@router.get("/me/matches")
def matches(
    bucket: Literal["recommended", "review", "excluded"] = "recommended",
    uid=Depends(owner),
    db=Depends(database),
):
    p = profile(uid, db)
    if not p["confirmed"]:
        return dict(confirmed=False, items=[])
    rows = db.execute(
        """SELECT j.*,coalesce(j.description,'') AS description,coalesce(j.location,'') AS location FROM catalogue_jobs j
    WHERE active AND NOT EXISTS(SELECT 1 FROM job_feedback f WHERE f.owner=%s AND f.company=j.company AND f.job_id=j.id AND state='dismissed')
    ORDER BY seen DESC NULLS LAST,company,id LIMIT 1000""",
        (uid,),
    ).fetchall()
    result = rank_jobs(
        [r for r in rows if safe(r)],
        p["fields"],
        "",
        True,
        use_semantics=False,
        bucket=bucket,
    )
    return dict(
        confirmed=True,
        items=[
            dict(
                job=r,
                skills=s,
                requirements=requirement_evidence(r, *eligibility(r, p["fields"])),
            )
            for r, s, _ in result[:50]
        ],
    )


class Role(Input):
    company: str = Field(min_length=1, max_length=200)
    job_id: str = Field(min_length=1, max_length=200)


class Feedback(Role):
    state: Literal["saved", "dismissed", "clear"]
    reminder: date | None = None


@router.put("/me/roles")
def feedback(body: Feedback, uid=Depends(owner), db=Depends(database)):
    job(db, body.company, body.job_id)
    key = (uid, body.company, body.job_id)
    db.execute(
        "DELETE FROM job_feedback WHERE owner=%s AND company=%s AND job_id=%s", key
    )
    db.execute(
        "DELETE FROM job_reminders WHERE owner=%s AND company=%s AND job_id=%s", key
    )
    if body.state != "clear":
        db.execute("INSERT INTO job_feedback VALUES(%s,%s,%s,%s)", (*key, body.state))
    if body.reminder:
        db.execute(
            "INSERT INTO job_reminders VALUES(%s,%s,%s,%s)",
            (*key, body.reminder.isoformat()),
        )
    return body


@router.get("/me/roles")
def roles(uid=Depends(owner), db=Depends(database)):
    return db.execute("SELECT * FROM job_feedback WHERE owner=%s", (uid,)).fetchall()


def owned(db, uid, aid):
    row = db.execute(
        "SELECT * FROM applications WHERE owner=%s AND id=%s FOR UPDATE", (uid, aid)
    ).fetchone()
    if not row:
        raise HTTPException(404)
    return row


class Kit(Input):
    resume: str
    cover: str
    answers: str
    reviewed: bool
    status: Literal[
        "Preparing",
        "Applied",
        "Assessment",
        "Interview",
        "Offer",
        "Rejected",
        "Withdrawn",
    ] = "Preparing"
    due: date | None = None


@router.put("/me/applications/{aid}")
def edit(aid: int, body: Kit, uid=Depends(owner), db=Depends(database)):
    owned(db, uid, aid)
    db.execute(
        "UPDATE applications SET status=%s WHERE id=%s AND owner=%s",
        (body.status, aid, uid),
    )
    db.execute(
        "INSERT INTO application_events VALUES(%s,%s,%s,%s)",
        (identifier(), aid, body.status, now()),
    )
    db.execute(
        "INSERT INTO application_followups(application,due) VALUES(%s,%s) ON CONFLICT(application) DO UPDATE SET due=excluded.due",
        (aid, body.due.isoformat() if body.due else ""),
    )
    vid = identifier()
    db.execute(
        "INSERT INTO application_versions VALUES(%s,%s,%s,%s,%s,'[]',%s,%s)",
        (vid, aid, body.resume, body.cover, body.answers, int(body.reviewed), now()),
    )
    return {"id": aid, "version": vid}


@router.post("/me/applications")
def create(body: Role, uid=Depends(owner), db=Depends(database)):
    row = job(db, body.company, body.job_id)
    p = profile(uid, db)
    if not p["confirmed"]:
        raise HTTPException(409, "Confirm profile first")
    aid = identifier()
    if not db.execute(
        "INSERT INTO applications(id,owner,company,job_id,title,url,description) VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id",
        (
            aid,
            uid,
            body.company,
            body.job_id,
            row["title"],
            row["url"],
            row["description"],
        ),
    ).fetchone():
        raise HTTPException(409)
    resume, cover, answers, checks = make_kit(row, p["fields"])
    db.execute(
        "INSERT INTO application_versions VALUES(%s,%s,%s,%s,%s,%s,0,%s)",
        (identifier(), aid, resume, cover, answers, json.dumps(checks), now()),
    )
    return {"id": aid, "checks": checks}


@router.get("/me/applications")
def tracker(uid=Depends(owner), db=Depends(database)):
    return dict(
        items=db.execute(
            "SELECT * FROM applications WHERE owner=%s ORDER BY id DESC", (uid,)
        ).fetchall()
    )


@router.get("/me/applications/{aid}")
def versions(aid: int, uid=Depends(owner), db=Depends(database)):
    application = owned(db, uid, aid)
    followup = db.execute(
        "SELECT due FROM application_followups WHERE application=%s", (aid,)
    ).fetchone()
    application["due"] = followup["due"] if followup else ""
    return dict(
        application=application,
        versions=db.execute(
            "SELECT * FROM application_versions WHERE application=%s ORDER BY created DESC",
            (aid,),
        ).fetchall(),
    )


@router.get("/me/applications/{aid}/{vid}/docx")
def docx(aid: int, vid: int, uid=Depends(owner), db=Depends(database)):
    owned(db, uid, aid)
    v = db.execute(
        "SELECT * FROM application_versions WHERE application=%s AND id=%s AND reviewed=1",
        (aid, vid),
    ).fetchone()
    if not v:
        raise HTTPException(404)
    doc = Document()
    for key in ("resume", "cover", "answers"):
        doc.add_paragraph(v[key] or "")
    buf = io.BytesIO()
    doc.save(buf)
    return Response(
        buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": "attachment; filename=kit.docx"},
    )


@router.get("/me/calendar")
def agenda(uid=Depends(owner), db=Depends(database)):
    return db.execute(
        """SELECT company title,due FROM job_reminders WHERE owner=%s
    UNION ALL SELECT title,due FROM applications a JOIN application_followups f ON a.id=f.application WHERE a.owner=%s AND due<>''
    UNION ALL SELECT skill,due FROM learning_plans p JOIN learning_tasks t ON p.id=t.plan WHERE p.owner=%s AND completed=0 ORDER BY due""",
        (uid, uid, uid),
    ).fetchall()


@router.get("/me/calendar.ics")
def calendar(uid=Depends(owner), db=Depends(database)):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CareerAgent//EN"]
    for event in agenda(uid, db):
        try:
            day = date.fromisoformat(event["due"] or "").strftime("%Y%m%d")
        except ValueError:
            continue

        title = (
            " ".join(event["title"].splitlines())
            .replace("\\", "\\\\")
            .replace(",", "\\,")
            .replace(";", "\\;")
        )
        lines.extend(
            [
                "BEGIN:VEVENT",
                "UID:" + digest(day + title),
                "DTSTAMP:" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                "DTSTART;VALUE=DATE:" + day,
                "SUMMARY:" + title,
                "END:VEVENT",
            ]
        )
    return Response(
        "\r\n".join(lines + ["END:VCALENDAR", ""]), media_type="text/calendar"
    )


class Notice(Input):
    consent: Literal[True]
    kind: Literal["email", "campus", "paste"]
    raw: str = Field(max_length=100000)
    fields: dict[str, str] = Field(max_length=6)


@router.post("/me/imports")
def notices(body: Notice, uid=Depends(owner), db=Depends(database)):
    try:
        rows = parse_import(body.kind, body.raw.encode(), body.fields)
    except (ValueError, LookupError):
        raise HTTPException(422, "Invalid notice")
    for row in rows:
        if not safe(row):
            raise HTTPException(422, "Provide a source link")
        data = json.dumps(row, sort_keys=True)
        db.execute(
            "INSERT INTO private_opportunities VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            (uid, digest(data), body.kind, data),
        )
    db.execute("INSERT INTO import_consent VALUES(%s) ON CONFLICT DO NOTHING", (uid,))
    db.execute(
        "INSERT INTO import_audit VALUES(%s,%s) ON CONFLICT(owner) DO UPDATE SET consent_at=excluded.consent_at",
        (uid, now()),
    )
    return rows


@router.get("/sources")
def sources(uid=Depends(owner), db=Depends(database)):
    if str(uid) not in os.getenv("CAREER_OPERATOR_IDS", "").split(","):
        raise HTTPException(403)
    return db.execute(
        "SELECT company,attempted,error IS NULL AS healthy FROM health ORDER BY company"
    ).fetchall()


class Password(Input):
    password: str = Field(max_length=256)
    confirmation: str = ""


@router.post("/me/privacy/{action}")
def privacy(
    action: Literal["export", "delete"],
    body: Password,
    request: Request,
    response: Response,
    uid=Depends(owner),
    db=Depends(database),
):
    throttle(request, "privacy")
    account = db.execute(
        "SELECT * FROM accounts WHERE id=%s FOR UPDATE", (uid,)
    ).fetchone()
    if not account or not check_password_hash(account["password"] or "", body.password):
        raise HTTPException(403)
    if action == "delete":
        if body.confirmation != "DELETE":
            raise HTTPException(422)
        db.execute("INSERT INTO deleted_accounts VALUES(%s)", (uid,))
        db.execute("DELETE FROM accounts WHERE id=%s", (uid,))
        response.delete_cookie("career")
        return {"deleted": True}
    result = {"email": account["email"]}
    result["purchases"] = db.execute(
        "SELECT id,amount,state FROM purchases WHERE owner=%s", (uid,)
    ).fetchall()
    for t in OWNER_TABLES:
        if t != "profile_vectors":
            result[t] = db.execute(
                sql.SQL("SELECT * FROM {} WHERE owner=%s").format(sql.Identifier(t)),
                (uid,),
            ).fetchall()
    for t, (key, parent) in CHILDREN.items():
        result[t] = db.execute(
            sql.SQL(
                "SELECT * FROM {} WHERE {} IN (SELECT id FROM {} WHERE owner=%s)"
            ).format(*map(sql.Identifier, (t, key, parent))),
            (uid,),
        ).fetchall()
    return result


class Practice(Role):
    due: date
    question: str = Field(default="", max_length=1000)
    local_consent: bool = False


@router.post("/me/practice")
def practice(
    body: Practice, request: Request, uid=Depends(owner), db=Depends(database)
):
    from coach import skill_evidence
    from ai_gateway import coach_response, enabled
    from job_description import description_points

    throttle(request, "coach")
    p = profile(uid, db)
    if not p["confirmed"]:
        raise HTTPException(409, "Confirm your profile")
    j = job(db, body.company, body.job_id)
    evidence = skill_evidence(j, p["fields"])
    revision = digest(j["description"] + json.dumps(p["fields"], sort_keys=True))
    plan = db.execute(
        """INSERT INTO learning_plans VALUES(%s,%s,%s,%s,%s,%s,1,%s)
        ON CONFLICT(owner,company,job_id,revision) DO NOTHING RETURNING id""",
        (identifier(), uid, body.company, body.job_id, revision, j["title"], now()),
    ).fetchone()
    if plan:
        for row in evidence[:5] or [
            dict(skill=j["title"], excerpt=j["description"][:500])
        ]:
            db.execute(
                "INSERT INTO learning_tasks(id,plan,skill,objective,due) VALUES(%s,%s,%s,%s,%s)",
                (
                    identifier(),
                    plan["id"],
                    row["skill"],
                    "Explain a real example or identify a gap for: " + row["excerpt"],
                    body.due.isoformat(),
                ),
            )
    advice = None
    if body.local_consent and enabled() and body.question:
        try:
            advice = coach_response(
                j, p["fields"], body.question, description_points(j["description"])
            )
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return dict(
        evidence=evidence,
        advice=advice
        or "Pick one requirement. Describe what you did, how you tested it and what you still need to learn.",
    )


@router.get("/me/learning-plans")
def plans(uid=Depends(owner), db=Depends(database)):
    return db.execute(
        """SELECT p.title,p.company,p.job_id,t.* FROM learning_plans p JOIN learning_tasks t ON t.plan=p.id WHERE p.owner=%s ORDER BY t.due,t.id""",
        (uid,),
    ).fetchall()


@router.put("/me/tasks/{task}")
def complete(task: int, completed: bool, uid=Depends(owner), db=Depends(database)):
    if not db.execute(
        "UPDATE learning_tasks SET completed=%s WHERE id=%s AND plan IN (SELECT id FROM learning_plans WHERE owner=%s) RETURNING id",
        (int(completed), task, uid),
    ).fetchone():
        raise HTTPException(404)
    return dict(completed=completed)


@router.get("/me/imports")
def inbox(uid=Depends(owner), db=Depends(database)):
    return [
        json.loads(row["data"])
        for row in db.execute(
            "SELECT data FROM private_opportunities WHERE owner=%s", (uid,)
        )
    ]


@router.delete("/me/imports")
def revoke(uid=Depends(owner), db=Depends(database)):
    db.execute(
        "DELETE FROM applications WHERE owner=%s AND id IN (SELECT application FROM application_context WHERE private_ref IS NOT NULL)",
        (uid,),
    )
    for name in (
        "import_consent",
        "import_audit",
        "import_preview",
        "private_opportunities",
    ):
        db.execute(
            sql.SQL("DELETE FROM {} WHERE owner=%s").format(sql.Identifier(name)),
            (uid,),
        )
    return {"revoked": True}


@router.get("/me/revisions")
def revisions(uid=Depends(owner), db=Depends(database)):
    return db.execute(
        "SELECT id,created,fields,evidence FROM profile_revisions WHERE owner=%s ORDER BY created DESC",
        (uid,),
    ).fetchall()


@router.post("/me/applications/{aid}/{vid}/restore")
def restore(aid: int, vid: int, uid=Depends(owner), db=Depends(database)):
    owned(db, uid, aid)
    result = db.execute(
        """INSERT INTO application_versions(id,application,resume,cover,answers,checks,reviewed,created)
    SELECT %s,application,resume,cover,answers,checks,0,%s FROM application_versions WHERE id=%s AND application=%s RETURNING id""",
        (identifier(), now(), vid, aid),
    ).fetchone()
    if not result:
        raise HTTPException(404)
    return result


@router.get("/me/alerts")
def alerts(uid=Depends(owner), db=Depends(database)):
    rows = db.execute(
        """SELECT a.*, r.owner IS NOT NULL AS read FROM career_alerts a LEFT JOIN alert_reads r
      USING(owner,company,job_id,kind,marker) WHERE a.owner=%s ORDER BY created DESC LIMIT 100""",
        (uid,),
    ).fetchall()
    return [r for r in rows if safe(r)]


@router.post("/me/alerts/read")
def mark_read(uid=Depends(owner), db=Depends(database)):
    result = db.execute(
        """INSERT INTO alert_reads SELECT owner,company,job_id,kind,marker FROM career_alerts WHERE owner=%s ON CONFLICT DO NOTHING""",
        (uid,),
    )
    return {"marked": result.rowcount}


class Source(Input):
    company: str = Field(min_length=1, max_length=200)


@router.post("/sources/refresh")
def refresh(body: Source, uid=Depends(owner), db=Depends(database)):
    from career import SOURCES

    if str(uid) not in os.getenv("CAREER_OPERATOR_IDS", "").split(","):
        raise HTTPException(403)
    if body.company not in SOURCES or body.company not in os.getenv(
        "CAREER_APPROVED_SOURCES", ""
    ).split(","):
        raise HTTPException(422)
    db.execute(
        "INSERT INTO source_tasks(company,state) VALUES(%s,'queued') ON CONFLICT DO NOTHING",
        (body.company,),
    )
    return {"scheduled": True}


class Preferences(Input):
    matches: bool
    deadlines: bool


@router.get("/me/preferences")
def preferences(uid=Depends(owner), db=Depends(database)):
    row = db.execute(
        "SELECT matches,deadlines FROM alert_preferences WHERE owner=%s", (uid,)
    ).fetchone()
    return Preferences(**row) if row else Preferences(matches=True, deadlines=True)


@router.put("/me/preferences")
def configure(body: Preferences, uid=Depends(owner), db=Depends(database)):
    db.execute(
        """INSERT INTO alert_preferences VALUES(%s,%s,%s) ON CONFLICT(owner)
    DO UPDATE SET matches=excluded.matches,deadlines=excluded.deadlines""",
        (uid, int(body.matches), int(body.deadlines)),
    )
    return body
