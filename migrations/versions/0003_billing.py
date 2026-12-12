from alembic import op

revision = "0003_billing"
down_revision = "0002_workspace"


def upgrade():
    op.execute(
        """CREATE TABLE purchases(id TEXT PRIMARY KEY,owner BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,session TEXT UNIQUE NOT NULL,amount BIGINT NOT NULL,intent TEXT UNIQUE,state TEXT NOT NULL CHECK(state IN ('pending','paid','refunding','refunded','cancelled')))"""
    )
    op.execute("CREATE INDEX ix_orders_owner ON purchases(owner,state)")
    op.execute(
        "CREATE TABLE billing_events(id TEXT PRIMARY KEY,purchase TEXT NOT NULL REFERENCES purchases(id) ON DELETE CASCADE)"
    )


def downgrade():
    op.drop_table("billing_events")
    op.drop_table("purchases")
