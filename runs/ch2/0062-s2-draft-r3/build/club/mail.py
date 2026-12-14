"""Queueing mail and writing it to the outbox."""
import json
import os
from datetime import datetime


def send(ctx, to, subject, body, kind):
    name = ctx.config.club_name
    ctx.db.execute(
        "INSERT INTO mail_queue (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
        (to, f"{name}: {subject}", f"{body}\n\n{name}\n", kind),
    )


def when(ctx, seconds):
    """A time as members read it: club time zone, 24-hour clock."""
    moment = datetime.fromtimestamp(seconds, ctx.config.zone)
    return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"


def deliver(db, outbox):
    for row in db.execute("SELECT * FROM mail_queue ORDER BY id").fetchall():
        path = os.path.join(outbox, f"{row['id']:08d}.json")
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "to": row["recipient"],
                    "subject": row["subject"],
                    "body": row["body"],
                    "kind": row["kind"],
                },
                handle,
            )
        os.replace(path + ".tmp", path)
        db.execute("DELETE FROM mail_queue WHERE id = ?", (row["id"],))
