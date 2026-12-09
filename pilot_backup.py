"""Copy or rehearse recovery of the local pilot SQLite stores."""

import argparse
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from time import monotonic


STORES = ("career.sqlite", "profiles.sqlite", "search.sqlite")


def copy_stores(source, destination):
    """Verify all copies before publishing a new directory."""
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if destination.exists():
        raise FileExistsError(f"Destination already exists: {destination}")
    if not (source / "profiles.sqlite").is_file():
        raise FileNotFoundError("The source does not contain profiles.sqlite")
    deadline = monotonic() + 60

    def progress(_status, _remaining, _total):
        if monotonic() > deadline:
            raise TimeoutError("SQLite backup exceeded its time limit")

    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        staged = Path(tmp) / "stores"
        staged.mkdir(mode=0o700)
        for name in STORES:
            original = source / name
            if not original.is_file():
                continue
            with closing(sqlite3.connect(original.as_uri() + "?mode=ro", uri=True)) as db:
                with closing(sqlite3.connect(staged / name)) as copy:
                    db.backup(copy, pages=128, progress=progress, sleep=0.1)
                    if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                        raise ValueError(f"Integrity check failed for {name}")
        if destination.exists():
            raise FileExistsError(f"Destination already exists: {destination}")
        staged.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Stopped pilot directory or verified backup")
    parser.add_argument("destination", type=Path, help="New directory for verified SQLite copies")
    args = parser.parse_args()
    copy_stores(args.source, args.destination)
    print(f"Verified SQLite copies saved in {args.destination}")
