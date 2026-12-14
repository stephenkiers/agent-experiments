"""Put a backup back. Stop the server first.

    DATA_DIR=./data python3 restore.py ./data/backups/club-....sqlite3

No old email is sent again. Everyone has to log in afresh, so that sessions and
links that had been ended do not come back.
"""

import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from club import config, files, trips
from club.app import App
from club.database import MIGRATIONS


def check(backup):
    try:
        with closing(sqlite3.connect(f"{backup.resolve().as_uri()}?mode=ro", uri=True)) as source:
            sound = source.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            source.execute("SELECT id FROM members LIMIT 1")
            version = source.execute("PRAGMA user_version").fetchone()[0]
    except sqlite3.Error as error:
        sys.exit(f"{backup} is not a usable backup: {error}")
    if not sound:
        sys.exit(f"{backup} is damaged; try an older one.")
    if version > len(MIGRATIONS):
        sys.exit(f"{backup} was made by a newer version of the service.")


def restore(data_dir, backup):
    check(backup)
    database = data_dir / "club.sqlite3"
    if backup.resolve() == database.resolve():
        sys.exit("That is the live database, not a backup.")
    try:
        config.load(data_dir)  # fail now rather than halfway through
    except config.ConfigError as error:
        sys.exit(f"Check {data_dir / 'config.json'}: {error}")
    aside = f"replaced-{datetime.now(timezone.utc):%Y%m%dT%H%M%S%fZ}.sqlite3"
    for suffix in ("", "-wal", "-shm"):
        current = data_dir / (database.name + suffix)
        if current.exists():
            current.rename(data_dir / (aside + suffix))
    with closing(sqlite3.connect(backup)) as source, closing(sqlite3.connect(database)) as target:
        source.backup(target)

    app = App(data_dir)
    with app.database.transaction() as db:
        for table in ("mail_queue", "sessions", "login_tokens", "login_requests"):
            db.execute(f"DELETE FROM {table}")
        trips.mark_due_reminders_sent(app, db)
    app.database.close()


def main():
    if len(sys.argv) != 2 or not os.environ.get("DATA_DIR"):
        sys.exit("Usage: DATA_DIR=... python3 restore.py BACKUP_FILE")
    data_dir, backup = Path(os.environ["DATA_DIR"]), Path(sys.argv[1])
    if not backup.is_file():
        sys.exit(f"No such file: {backup}")
    files.make_private(data_dir)
    held = files.lock(data_dir)
    restore(data_dir, backup)
    held.close()
    print("Restored. Start the server again.")


if __name__ == "__main__":
    main()
