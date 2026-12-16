from alembic import op

revision = "0008_names"
down_revision = "0007_search"


def upgrade():
    op.execute("ALTER TABLE sources ADD name_verified boolean")
    op.execute(
        """UPDATE sources SET name_verified=coalesce(trim(company),'')<>'' AND lower(trim(company))<>'unknown' WHERE status='approved'"""
    )
    op.execute("""ALTER TABLE sources ADD CONSTRAINT explicit_name CHECK(status<>'approved' OR
        (name_verified IS NOT NULL AND (NOT name_verified OR
        (coalesce(trim(company),'')<>'' AND lower(trim(company))<>'unknown'))))""")


def downgrade():
    op.execute("ALTER TABLE sources DROP COLUMN name_verified")
