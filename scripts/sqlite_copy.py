import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory


if len(sys.argv) != 3:
    raise SystemExit("Usage: sqlite_copy.py SOURCE TARGET")

source = Path(sys.argv[1]).resolve()
target = Path(sys.argv[2]).resolve()

if target.exists():
    raise SystemExit(f"Target already exists: {target}")

with TemporaryDirectory(dir=target.parent, prefix=".sqlite-copy-") as directory:
    snapshot = Path(directory) / "snapshot.db"
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
        with closing(sqlite3.connect(snapshot)) as backup:
            original.backup(backup)
            if backup.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise SystemExit("SQLite integrity check failed")

    os.link(snapshot, target)

print(f"Verified SQLite copy: {target}")