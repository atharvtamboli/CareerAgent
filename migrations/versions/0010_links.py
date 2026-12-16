from alembic import op

revision = "0010_links"
down_revision = "0009_places"


def upgrade():
    op.execute("""CREATE TABLE IF NOT EXISTS discovery_link_checks (
        url_hash text PRIMARY KEY, checked_at timestamptz NOT NULL,code integer,
        consecutive_dead integer NOT NULL DEFAULT 0)""")


def downgrade():
    op.drop_table("discovery_link_checks")
