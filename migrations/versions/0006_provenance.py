from alembic import op

revision="0006_provenance"
down_revision="0005_registry"


def upgrade():
    op.execute("""ALTER TABLE catalogue_jobs ADD source_id bigint REFERENCES sources,
    ADD source_url text, ADD platform text, ADD first_seen timestamptz,
    ADD last_seen timestamptz, ADD verification text, ADD employment_type text""")
    op.execute("CREATE INDEX catalogue_source ON catalogue_jobs(source_id)")


def downgrade():
    op.execute("""ALTER TABLE catalogue_jobs DROP source_id, DROP source_url,
    DROP platform, DROP first_seen, DROP last_seen, DROP verification, DROP employment_type""")
