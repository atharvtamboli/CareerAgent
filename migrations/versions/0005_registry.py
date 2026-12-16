from alembic import op

revision = "0005_registry"
down_revision = "0004_journey"


def upgrade():
    op.execute("""CREATE TABLE sources(
        id bigserial PRIMARY KEY, platform text NOT NULL, slug text NOT NULL,
        company text, status text NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','approved','rejected')),
        policy text NOT NULL, upstream_rev text NOT NULL,
        UNIQUE(platform,slug))""")
    op.execute("""CREATE TABLE source_health(
        source_id bigint PRIMARY KEY REFERENCES sources,
        last_success timestamptz,last_failure timestamptz,error text,
        job_count integer,india integer,remote integer,
        failures integer NOT NULL DEFAULT 0,next_run timestamptz DEFAULT now())""")
    op.execute("""CREATE TABLE discovery_sessions(
        id bigserial PRIMARY KEY, started timestamptz DEFAULT now(),finished timestamptz)""")
    op.execute("""CREATE TABLE discovery_tasks(
        session_id bigint REFERENCES discovery_sessions,source_id bigint REFERENCES sources,
        outcome text NOT NULL,PRIMARY KEY(session_id,source_id))""")


def downgrade():
    for table in ("discovery_tasks","discovery_sessions","source_health","sources"):
        op.drop_table(table)
