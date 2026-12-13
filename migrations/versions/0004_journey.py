from alembic import op

revision = "0004_journey"
down_revision = "0003_billing"


def upgrade():
    op.execute("ALTER TABLE catalogue_jobs ADD COLUMN posted_at TEXT")
    op.execute(
        "ALTER TABLE alert_preferences ADD COLUMN progress JSONB NOT NULL DEFAULT '{}'::jsonb, ADD COLUMN journey JSONB NOT NULL DEFAULT '{}'::jsonb"
    )
    op.execute(
        "ALTER TABLE career_alerts ADD COLUMN desktop_claimed BOOLEAN NOT NULL DEFAULT false"
    )


def downgrade():
    op.execute("ALTER TABLE career_alerts DROP COLUMN desktop_claimed")
    op.execute(
        "ALTER TABLE alert_preferences DROP COLUMN progress, DROP COLUMN journey"
    )
    op.execute("ALTER TABLE catalogue_jobs DROP COLUMN posted_at")
