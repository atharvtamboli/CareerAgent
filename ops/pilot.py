from pathlib import Path
from profile_app import create_app

app = create_app(
    Path("/data/profiles.sqlite"), jobs_database=Path("/data/career.sqlite")
)
