"""Reusable public embeddings. Private query vectors are cached in process only."""
import hashlib
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from pilot.job_description import description_points, highlights


def job_hash(job):
    return hashlib.sha256((job["title"] + "\n" + job["description"]).encode()).hexdigest()


def model_revision():
    from core.matching import model_path
    path = model_path()
    if not path:
        return None
    files = sorted(p for p in Path(path).rglob("*") if p.is_file() and ".cache" not in p.parts)
    signature = "|".join(f"{p.name}:{p.stat().st_size}:{p.stat().st_mtime_ns}" for p in files)
    return hashlib.sha256((str(path) + signature + "requirements-v1").encode()).hexdigest()


def prepare(db):
    db.execute("""CREATE TABLE IF NOT EXISTS job_vectors(company TEXT,id TEXT,content_hash TEXT,
        model_revision TEXT, vector BLOB, PRIMARY KEY(company,id,model_revision))""")


def passage(job):
    points = highlights(description_points(job["description"]))
    return job["title"] + "\n" + "\n".join(points or description_points(job["description"])[:6])


def index_vectors(database):
    from core.matching import semantic_model
    from pilot.career import initialize
    revision = model_revision()
    if not revision:
        return 0
    with closing(sqlite3.connect(database, timeout=20)) as db:
        db.row_factory = sqlite3.Row
        initialize(db)
        prepare(db)
        existing = {(r["company"],r["id"]):r["content_hash"] for r in db.execute(
            "SELECT company,id,content_hash FROM job_vectors WHERE model_revision=?",(revision,))}
        rows = [r for r in db.execute("SELECT * FROM jobs WHERE active=1")
                if existing.get((r["company"],r["id"])) != job_hash(r)]
        if not rows:
            return 0
        try:
            model = semantic_model()
        except (ImportError, OSError, ValueError):
            return 0
        for start in range(0,len(rows),32):
            batch = rows[start:start+32]
            vectors = model.encode([passage(r) for r in batch],normalize_embeddings=True,show_progress_bar=False)
            with db:
                db.executemany("INSERT OR REPLACE INTO job_vectors VALUES(?,?,?,?,?)",
                    [(r["company"],r["id"],job_hash(r),revision,v.astype("float32").tobytes()) for r,v in zip(batch,vectors)])
        return len(rows)


@lru_cache(maxsize=64)
def query_vector(owner, revision, text):
    from core.matching import semantic_model
    return semantic_model().encode(text,normalize_embeddings=True,show_progress_bar=False)


def profile_text(fields):
    return " ".join(fields.get(k,"")[:1000] for k in ("roles","skills","degree","projects")).strip()


def index_profiles(database):
    """Persist only the current confirmed profile vector in the private database."""
    from core.matching import semantic_model
    import json
    revision = model_revision()
    if not revision:
        return 0
    with closing(sqlite3.connect(database,timeout=20)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS profile_vectors(owner INTEGER PRIMARY KEY,
            fingerprint TEXT NOT NULL,model_revision TEXT NOT NULL,vector BLOB NOT NULL)""")
        db.execute("DELETE FROM profile_vectors WHERE owner NOT IN (SELECT owner FROM profiles WHERE confirmed=1)")
        known = dict(db.execute("SELECT owner,fingerprint FROM profile_vectors WHERE model_revision=?",(revision,)))
        db.commit()
        changed = []
        for owner,raw in db.execute("SELECT owner,fields FROM profiles WHERE confirmed=1"):
            content = profile_text(json.loads(raw))
            fingerprint = hashlib.sha256(content.encode()).hexdigest()
            if content and known.get(owner)!=fingerprint:
                changed.append((owner,content,fingerprint))
        if not changed:
            return 0
        try:
            model = semantic_model()
        except (ImportError,OSError,ValueError):
            return 0
        vectors=model.encode([r[1] for r in changed],normalize_embeddings=True,show_progress_bar=False)
        written=0
        with db:
            db.execute('BEGIN IMMEDIATE')
            for (owner,_,h),v in zip(changed,vectors):
                current=db.execute('SELECT fields FROM profiles WHERE owner=? AND confirmed=1',(owner,)).fetchone()
                if current and hashlib.sha256(profile_text(json.loads(current[0])).encode()).hexdigest()==h:
                    db.execute('INSERT OR REPLACE INTO profile_vectors VALUES(?,?,?,?)',(owner,h,revision,v.astype('float32').tobytes()))
                    written+=1
        return written


def cached_scores(database, rows, fields, owner, profile_path=None):
    revision = model_revision()
    if not revision or not rows:
        return {}
    try:
        import numpy as np
        with closing(sqlite3.connect(database,timeout=5)) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='job_vectors'").fetchone():
                return {}
            vectors = {(c,j):(h,v) for c,j,h,v in db.execute(
                "SELECT company,id,content_hash,vector FROM job_vectors WHERE model_revision=?",(revision,))}
        profiles = profile_text(fields)
        selected = [(job,vectors[(job["company"],job["id"])][1]) for job in rows
                    if (job["company"],job["id"]) in vectors
                    and vectors[(job["company"],job["id"])][0] == job_hash(job)]
        if not selected or not profiles:
            return {}
        if profile_path:
            fingerprint = hashlib.sha256(profiles.encode()).hexdigest()
            with closing(sqlite3.connect(profile_path,timeout=5)) as db:
                row=db.execute("SELECT vector FROM profile_vectors WHERE owner=? AND fingerprint=? AND model_revision=?",
                               (owner,fingerprint,revision)).fetchone()
            if row is None:
                return {}
            query=np.frombuffer(row[0],dtype="float32")
        else:
            query = query_vector(owner,revision,profiles)
        return {(job["company"],job["id"]):float(np.frombuffer(vector,dtype="float32") @ query)
                for job,vector in selected}
    except (ImportError, OSError, ValueError, sqlite3.Error):
        return {}


def lexical_scores(database, fields):
    from core.matching import tokens
    terms = sorted(tokens(fields.get("roles","")+" "+fields.get("skills","")) -
                   {"intern","internship","engineer","and","the"})[:40]
    if not terms:
        return {}
    query = " OR ".join('"' + term.replace('"','""') + '"' for term in terms)
    try:
        with closing(sqlite3.connect(database,timeout=5)) as db:
            rows = db.execute("""SELECT company,id FROM job_search WHERE job_search MATCH ?
                ORDER BY bm25(job_search,0,0,4,1) LIMIT 300""",(query,)).fetchall()
        return {tuple(row):1/(60+rank) for rank,row in enumerate(rows,1)}
    except sqlite3.Error:
        return {}

if __name__ == "__main__":
    print("New public vectors:",index_vectors(Path(__file__).resolve().parents[1]/"career.sqlite"))
