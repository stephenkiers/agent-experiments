"""Outgoing email.

Messages are queued in the database, in the same transaction as the change they
report, and written to the outbox once that has been saved.
"""

import json
import os


def queue(db, recipient, kind, subject, body):
    db.execute(
        "INSERT INTO mail (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
        (recipient, subject, body, kind),
    )


def flush(db, data_dir):
    outbox = data_dir / "outbox"
    outbox.mkdir(exist_ok=True)
    for row in db.execute("SELECT * FROM mail ORDER BY id").fetchall():
        message = {
            "to": row["recipient"],
            "subject": row["subject"],
            "body": row["body"],
            "kind": row["kind"],
        }
        # Write elsewhere first so nobody ever reads half a message.
        draft = data_dir / "mail.tmp"
        draft.write_text(json.dumps(message, indent=2), encoding="utf-8")
        os.replace(draft, outbox / f"{row['id']:08d}.json")
        with db:
            db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))


def when(starts_at, zone):
    """A time as the club would say it, e.g. 'Saturday 1 May 2027 at 09:00 BST'."""
    local = starts_at.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M %Z}"
