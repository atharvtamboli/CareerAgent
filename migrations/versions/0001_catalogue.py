"""Create the public employer catalogue."""
from alembic import op
import sqlalchemy as sa

revision = "0001_catalogue"
down_revision = None


def upgrade():
    op.create_table("catalogue_jobs",
        sa.Column("company", sa.Text(), primary_key=True),
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("location", sa.Text()),
        sa.Column("url", sa.Text()),
        sa.Column("description", sa.Text()),
        sa.Column("seen", sa.Text()),
        sa.Column("active", sa.Boolean(), nullable=False))
    op.create_index("ix_catalogue_active_key","catalogue_jobs",["active","company","id"])


def downgrade():
    op.drop_table("catalogue_jobs")
