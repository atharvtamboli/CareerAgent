TABLES = [
    "catalogue_jobs",
    "deleted_accounts",
    "accounts",
    "google_identities",
    "profiles",
    "resume_pending",
    "profile_revisions",
    "board_suggestions",
    "applications",
    "application_versions",
    "application_events",
    "application_followups",
    "application_context",
    "job_feedback",
    "career_alerts",
    "job_reminders",
    "alert_reads",
    "alert_preferences",
    "worker_status",
    "learning_plans",
    "learning_tasks",
    "import_consent",
    "private_opportunities",
    "import_preview",
    "import_audit",
    "health",
    "discovered_sources",
    "job_metadata",
    "job_versions",
    "source_state",
    "source_registry",
    "source_tasks",
    "search_usage",
    "discovery_limits",
    "purchases",
    "billing_events",
]
import argparse
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
from psycopg.rows import dict_row


def checksum(records):
    rows = sorted(json.dumps(r, sort_keys=True, separators=(",", ":")) for r in records)
    return [len(rows), hashlib.sha256("\n".join(rows).encode()).hexdigest()]


def legacy(paths):
    data = {}
    for path in paths:
        with closing(
            sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        ) as src:
            src.row_factory = sqlite3.Row
            src.execute("BEGIN")
            names = {
                row[0]
                for row in src.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            for table in TABLES:
                name = "jobs" if table == "catalogue_jobs" else table
                if name not in names:
                    continue
                if table in data:
                    raise ValueError("Duplicate input table " + name)
                data[table] = [
                    dict(row) for row in src.execute(f'SELECT * FROM "{name}"')
                ]
                if name == "jobs":
                    for row in data[table]:
                        row["active"] = bool(row["active"])
    if not data:
        raise ValueError("No supported tables")
    return data


def read(db, table):
    return db.execute(
        sql.SQL("SELECT * FROM {}").format(sql.Identifier(table))
    ).fetchall()


def reconcile(db, data, rollback=False):
    if not data or not set(data) <= set(TABLES):
        raise ValueError("Unknown snapshot schema")
    result = {}
    with db.transaction(force_rollback=rollback):
        db.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        for table in TABLES:
            if table not in data:
                continue
            rows = data[table]
            for record in rows:
                if table == "catalogue_jobs":
                    record.setdefault("posted_at", None)
                elif table == "alert_preferences":
                    record.setdefault("journey", {})
                    record.setdefault("progress", {})
                elif table == "career_alerts":
                    record.setdefault("desktop_claimed", False)
            expected = checksum(rows)
            if rows:
                columns = sorted(rows[0])
                stmt = sql.SQL(
                    "INSERT INTO {} ({}) VALUES ({}) ON CONFLICT DO NOTHING"
                ).format(
                    sql.Identifier(table),
                    sql.SQL(",").join(map(sql.Identifier, columns)),
                    sql.SQL(",").join(sql.Placeholder() for _ in columns),
                )
                with db.cursor() as cur:
                    cur.executemany(
                        stmt,
                        [
                            [
                                Jsonb(r[c]) if isinstance(r[c], dict) else r[c]
                                for c in columns
                            ]
                            for r in rows
                        ],
                    )
            result[table] = checksum(read(db, table))
            if result[table] != expected:
                raise ValueError("Count or checksum mismatch for " + table)
    return result


def backup(db, path):
    with db.transaction():
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        data = {t: read(db, t) for t in TABLES}
    payload = dict(records=data, checks={t: checksum(v) for t, v in data.items()})
    with os.fdopen(
        os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "w", encoding="utf8"
    ) as f:
        json.dump(payload, f)


def restore(db, path, rollback=False):
    obj = json.loads(path.read_text(encoding="utf8"))
    data = obj["records"]
    if set(data) != set(TABLES) or obj["checks"] != {
        t: checksum(v) for t, v in data.items()
    }:
        raise ValueError("Invalid backup")
    return reconcile(db, data, rollback)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["migrate", "backup", "restore"])
    p.add_argument("files", type=Path, nargs="+")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    if args.action != "migrate" and len(args.files) != 1:
        p.error("Specify one snapshot path")
    if args.dry_run and args.action == "backup":
        p.error("Backup always writes a new file")
    with psycopg.connect(
        os.environ["DATABASE_URL"].replace("postgresql+asyncpg:", "postgresql:"),
        row_factory=dict_row,
        autocommit=True,
    ) as db:
        if args.action == "backup":
            backup(db, args.files[0])
        elif args.action == "restore":
            print(restore(db, args.files[0], args.dry_run))
        else:
            print(reconcile(db, legacy(args.files), args.dry_run))
