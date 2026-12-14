import sys, tempfile, sqlite3
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pilot.profile_app import create_app
from pilot.career import initialize, record
from api.main import create_api
import uvicorn, threading

if __name__ == "__main__":
    temp = tempfile.TemporaryDirectory()
    folder = temp.name
    root = Path(folder)
    jobs = root / "jobs.sqlite"
    with closing(sqlite3.connect(jobs)) as db:
        initialize(db)
        for i, (co, title, loc) in enumerate(
            [
                ("Acorn Labs", "Software Engineer Intern", "Bengaluru, India"),
                ("Harbor", "Product Designer", "Mumbai, India"),
                ("Oriole", "Data Analyst Intern", "Remote, India"),
                ("Birch", "Platform Engineer", "Pune, India"),
            ]
        ):
            record(
                db,
                co,
                {
                    str(i): (
                        title,
                        loc,
                        "https://example.org/" + str(i),
                        "Python. Applicants must be graduating in 2028.",
                    )
                },
                None,
                datetime.now(timezone.utc).isoformat(),
            )
    flask = create_app(root / "profiles.sqlite", jobs_database=jobs)
    threading.Thread(
        target=lambda: flask.run(host="127.0.0.1", port=15051, use_reloader=False),
        daemon=True,
    ).start()
    uvicorn.run(create_api(jobs), host="127.0.0.1", port=18001, access_log=False)
