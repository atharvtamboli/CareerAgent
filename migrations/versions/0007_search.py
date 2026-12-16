from alembic import op

revision="0007_search"
down_revision="0006_provenance"


def upgrade():
    op.execute("ALTER TABLE catalogue_jobs ADD apply_url text, ADD remote boolean")


def downgrade():
    op.execute("ALTER TABLE catalogue_jobs DROP apply_url, DROP remote")
