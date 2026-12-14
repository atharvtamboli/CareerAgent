"""Reserve the local pilot's daily provider budget atomically across web requests."""
from datetime import datetime, timezone


def reserve_search(db, owner):
    day = datetime.now(timezone.utc).date().isoformat()
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS discovery_limits(day TEXT, owner INTEGER, uses INTEGER NOT NULL, PRIMARY KEY(day,owner))")
        db.execute("DELETE FROM discovery_limits WHERE day < ?", (day,))
        total, personal = db.execute(
            "SELECT COALESCE(SUM(uses),0), COALESCE(SUM(CASE WHEN owner=? THEN uses ELSE 0 END),0) FROM discovery_limits WHERE day=?",
            (owner, day),
        ).fetchone()
        if total >= 20 or personal >= 4:
            return False
        db.execute("INSERT INTO discovery_limits VALUES(?,?,1) ON CONFLICT(day,owner) DO UPDATE SET uses=uses+1", (day, owner))
        return True

def reserve_login(db, address, email, secret):
    """Bound attempts by address and identifier without retaining raw PII.

    Pass address=None for signed-in callers: their identifier is the account, so
    everyone behind one proxy address does not share a single 60-attempt bucket.
    """
    import hashlib
    import hmac
    import time
    window = int(time.time()) // 900
    key = secret.encode() if isinstance(secret, str) else secret
    sources = [("email:"+email, 15)]
    if address is not None:
        sources.insert(0, ("ip:"+address, 60))
    buckets = [(hmac.new(key, value.encode(), hashlib.sha256).hexdigest(), limit)
               for value, limit in sources]
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS login_limits(window INTEGER,key TEXT,count INTEGER,PRIMARY KEY(window,key))")
        db.execute("DELETE FROM login_limits WHERE window < ?",(window,))
        for identifier, limit in buckets:
            row = db.execute("SELECT count FROM login_limits WHERE window=? AND key=?",(window,identifier)).fetchone()
            if row and row[0] >= limit:
                return False
        db.executemany("INSERT INTO login_limits VALUES(?,?,1) ON CONFLICT(window,key) DO UPDATE SET count=count+1",
                       [(window,identifier) for identifier,_ in buckets])
        return True
