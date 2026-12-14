"""Dated copies of the database, and putting one back."""
import os
import re
import shutil
import sqlite3
import time
from datetime import datetime

from . import reminders
from .db import DATABASE, Store

_DAILY = re.compile(r"club-\d{4}-\d{2}-\d{2}\.db")


def daily(store, now, settings):
    """Make today's copy if there isn't one, and drop the oldest beyond the limit."""
    folder = os.path.join(store.data_dir, settings.backup_dir)
    today = datetime.fromtimestamp(now, settings.zone).date().isoformat()
    path = os.path.join(folder, f"club-{today}.db")
    if os.path.exists(path):
        return
    os.makedirs(folder, exist_ok=True)
    store.copy_to(path)
    copies = sorted(name for name in os.listdir(folder) if _DAILY.fullmatch(name))
    for name in copies[: -settings.backups_kept]:
        os.remove(os.path.join(folder, name))


def _check_and_empty(path):
    """Make sure the copy is sound, then drop what must not come back to life:
    unsent emails, and logins that may since have been ended."""
    db = sqlite3.connect(path)
    try:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("That backup is damaged.")
        for table in ("mail_queue", "credentials"):
            db.execute(f"DELETE FROM {table}")
        db.commit()
    except sqlite3.Error as error:
        raise ValueError(f"That is not a usable backup: {error}") from None
    finally:
        db.close()


def restore(data_dir, backup, context_for):
    """Replace the database with a backup. The server must not be running.

    Returns the folder the replaced database was moved to (it is kept).
    """
    if not os.path.isfile(backup):
        raise ValueError(f"No such file: {backup}")
    live = os.path.join(data_dir, DATABASE)
    incoming = live + ".restoring"
    shutil.copyfile(backup, incoming)
    try:
        _check_and_empty(incoming)
    except ValueError:
        os.remove(incoming)
        raise
    aside = os.path.join(data_dir, f"replaced-{time.strftime('%Y%m%d-%H%M%S')}")
    os.makedirs(aside)
    for suffix in ("", "-journal", "-wal", "-shm"):
        if os.path.exists(live + suffix):
            os.replace(live + suffix, os.path.join(aside, DATABASE + suffix))
    os.replace(incoming, live)
    store = Store(data_dir)
    with store.transaction() as db:
        reminders.treat_due_as_sent(context_for(db))
    return aside
