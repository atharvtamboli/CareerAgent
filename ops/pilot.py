from pathlib import Path
from pilot.profile_app import create_app

app = create_app(
    Path("/data/profiles.sqlite"), jobs_database=Path("/data/career.sqlite")
)
