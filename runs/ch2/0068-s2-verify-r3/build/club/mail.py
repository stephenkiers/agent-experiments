"""Queueing emails and writing them to DATA_DIR/outbox/."""

import json
import os
from pathlib import Path

from . import clock

SIGN_OFF = "\n\nThe walking club"


def queue(ctx, to, kind, subject, body):
    ctx.db.execute(
        "INSERT INTO mail (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
        (to, subject, body + SIGN_OFF, kind),
    )


def about_trip(ctx, member, trip, kind, subject, message):
    """An email to one member about one trip, naming the trip and its time."""
    body = (
        f"Hello {member['name']},\n\n{message}\n\n"
        f"Trip: {trip['title']}\nStarts: {clock.in_words(trip['starts_at'], ctx.config.timezone)}"
    )
    if trip["description"]:
        body += f"\n\n{trip['description']}"
    queue(ctx, member["email"], kind, f"{subject}: {trip['title']}", body)


def deliver(store, data_dir):
    """Write every queued email to the outbox, one JSON file each."""
    data_dir = Path(data_dir)
    outbox = data_dir / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    with store.transaction() as db:
        for row in db.execute("SELECT * FROM mail ORDER BY id").fetchall():
            message = {"to": row["recipient"], "subject": row["subject"], "body": row["body"], "kind": row["kind"]}
            # Written elsewhere first so that nobody ever reads half a file.
            partial = data_dir / "mail.partial"
            partial.write_text(json.dumps(message, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(partial, outbox / f"{row['id']:010d}.json")
            db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
