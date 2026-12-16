from alembic import op
from sqlalchemy import text
from core.locations import places

revision = "0009_places"
down_revision = "0008_names"


def upgrade():
    op.execute("ALTER TABLE catalogue_jobs ADD city text, ADD country text")
    db = op.get_bind()
    items = []
    for location in db.execute(
        text("SELECT DISTINCT location FROM catalogue_jobs")
    ).scalars():
        city, country = places(location)
        if city or country:
            items.append(dict(city=city, country=country, label=location))
    if items:
        op.execute(
            "CREATE TEMP TABLE normalized_places(label text PRIMARY KEY,city text,country text) ON COMMIT DROP"
        )
        db.execute(
            text("INSERT INTO normalized_places VALUES (:label,:city,:country)"), items
        )
        op.execute("""UPDATE catalogue_jobs j SET city=p.city,country=p.country
                     FROM normalized_places p WHERE j.location=p.label""")


def downgrade():
    op.execute("ALTER TABLE catalogue_jobs DROP city,DROP country")
