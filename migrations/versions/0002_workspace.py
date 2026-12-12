"""Preserve pilot IDs and bind private records to their owner."""

from alembic import op

revision = "0002_workspace"
down_revision = "0001_catalogue"

TABLES = {
    "deleted_accounts": "id BIGINT PRIMARY KEY",
    "accounts": "id BIGINT PRIMARY KEY, email TEXT UNIQUE, password TEXT",
    "google_identities": "subject TEXT PRIMARY KEY,owner BIGINT UNIQUE NOT NULL REFERENCES accounts(id) ON DELETE CASCADE",
    "profiles": "owner BIGINT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE, fields TEXT NOT NULL, evidence TEXT NOT NULL DEFAULT '', confirmed BIGINT NOT NULL DEFAULT 0",
    "resume_pending": "owner BIGINT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE, evidence TEXT NOT NULL",
    "profile_revisions": "id BIGINT PRIMARY KEY, owner BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, fields TEXT NOT NULL, evidence TEXT NOT NULL, provenance TEXT NOT NULL, created TEXT NOT NULL",
    "board_suggestions": "url TEXT PRIMARY KEY",
    "applications": "id BIGINT PRIMARY KEY, owner BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, company TEXT, job_id TEXT, title TEXT, url TEXT, description TEXT, status TEXT NOT NULL DEFAULT 'Preparing', UNIQUE(owner,company,job_id)",
    "application_versions": "id BIGINT PRIMARY KEY, application BIGINT NOT NULL REFERENCES applications(id) ON DELETE CASCADE, resume TEXT, cover TEXT, answers TEXT, checks TEXT, reviewed BIGINT NOT NULL, created TEXT NOT NULL",
    "application_events": "id BIGINT PRIMARY KEY, application BIGINT REFERENCES applications(id) ON DELETE CASCADE, status TEXT, created TEXT",
    "application_followups": "application BIGINT PRIMARY KEY REFERENCES applications(id) ON DELETE CASCADE, due TEXT, next_action TEXT, notes TEXT",
    "application_context": "application BIGINT PRIMARY KEY REFERENCES applications(id) ON DELETE CASCADE, profile_revision BIGINT, job_snapshot TEXT, profile_snapshot TEXT, private_ref TEXT",
    "job_feedback": "owner BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, company TEXT, job_id TEXT, state TEXT NOT NULL, PRIMARY KEY(owner,company,job_id)",
    "career_alerts": "owner BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, company TEXT, job_id TEXT, kind TEXT, marker TEXT, title TEXT NOT NULL, url TEXT NOT NULL, created TEXT NOT NULL, PRIMARY KEY(owner,company,job_id,kind,marker)",
    "job_reminders": "owner BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, company TEXT, job_id TEXT, due TEXT, PRIMARY KEY(owner,company,job_id)",
    "alert_reads": "owner BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, company TEXT, job_id TEXT, kind TEXT, marker TEXT, PRIMARY KEY(owner,company,job_id,kind,marker)",
    "alert_preferences": "owner BIGINT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE, matches BIGINT NOT NULL DEFAULT 1, deadlines BIGINT NOT NULL DEFAULT 1",
    "worker_status": "id BIGINT PRIMARY KEY, started TEXT, finished TEXT, message TEXT, lease_until DOUBLE PRECISION",
    "learning_plans": "id BIGINT PRIMARY KEY, owner BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, company TEXT, job_id TEXT, revision TEXT, title TEXT, hours BIGINT, created TEXT, UNIQUE(owner,company,job_id,revision)",
    "learning_tasks": "id BIGINT PRIMARY KEY, plan BIGINT NOT NULL REFERENCES learning_plans(id) ON DELETE CASCADE, skill TEXT, objective TEXT, due TEXT, completed BIGINT DEFAULT 0, notes TEXT DEFAULT ''",
    "import_consent": "owner BIGINT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE",
    "private_opportunities": "owner BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, fingerprint TEXT, kind TEXT, data TEXT, PRIMARY KEY(owner,fingerprint)",
    "import_preview": "owner BIGINT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE, kind TEXT, data TEXT",
    "import_audit": "owner BIGINT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE, consent_at TEXT NOT NULL",
    "health": "company TEXT PRIMARY KEY, attempted TEXT, error TEXT",
    "discovered_sources": "company TEXT PRIMARY KEY, kind TEXT NOT NULL, url TEXT UNIQUE NOT NULL",
    "job_metadata": "company TEXT, id TEXT, data TEXT NOT NULL, content_hash TEXT NOT NULL, first_seen TEXT NOT NULL, PRIMARY KEY(company,id)",
    "job_versions": "company TEXT, id TEXT, content_hash TEXT, data TEXT, observed TEXT, PRIMARY KEY(company,id,content_hash)",
    "source_state": "company TEXT PRIMARY KEY, last_success TEXT, suspicious_hash TEXT",
    "source_registry": "company TEXT PRIMARY KEY, kind TEXT, endpoint TEXT, careers_url TEXT, focus TEXT, publication_review TEXT",
    "source_tasks": "company TEXT PRIMARY KEY, state TEXT NOT NULL, attempts BIGINT NOT NULL DEFAULT 0, next_attempt DOUBLE PRECISION DEFAULT 0, lease_until DOUBLE PRECISION DEFAULT 0, attempt_id TEXT, error TEXT",
    "search_usage": "day TEXT PRIMARY KEY, count BIGINT",
    "discovery_limits": "day TEXT, owner BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, uses BIGINT NOT NULL, PRIMARY KEY(day,owner)",
}


def upgrade():
    for name, definition in TABLES.items():
        op.execute(f"CREATE TABLE {name} ({definition})")
        if (
            "owner BIGINT" in definition
            and "owner BIGINT PRIMARY KEY" not in definition
        ):
            op.execute(f"CREATE INDEX ix_{name}_owner ON {name}(owner)")
    op.execute(
        "CREATE INDEX ix_application_versions_parent ON application_versions(application,id)"
    )
    op.execute("CREATE INDEX ix_tasks_plan ON learning_tasks(plan)")
    op.execute("CREATE INDEX ix_alerts_time ON career_alerts(owner,created)")
    op.execute(
        "CREATE INDEX ix_catalogue_search ON catalogue_jobs USING gin(to_tsvector('simple',coalesce(title,'') || ' ' || coalesce(description,'')))"
    )
    op.execute(
        "CREATE TABLE sessions (digest TEXT PRIMARY KEY, owner BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, expires TIMESTAMPTZ NOT NULL)"
    )
    op.execute("CREATE INDEX ix_sessions_owner ON sessions(owner)")
    op.execute(
        "CREATE TABLE rate_limits (bucket TEXT PRIMARY KEY, attempts INTEGER NOT NULL, expires TIMESTAMPTZ NOT NULL)"
    )


def downgrade():
    op.drop_table("rate_limits")
    op.drop_table("sessions")
    op.drop_index("ix_catalogue_search", table_name="catalogue_jobs")
    for name in reversed(TABLES):
        op.drop_table(name)

