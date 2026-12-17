"""Queuing and delivering email.

There is no mail server: "delivery" is one JSON file per message in the outbox.
To send real mail, change `deliver`.
"""

import json
import os

SIGN_OFF = "\n\nThe walking club"


def queue(db, to, subject, body, kind):
    db.execute(
        "INSERT INTO mail (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
        (to, subject, body + SIGN_OFF, kind),
    )


def deliver(db, data_dir):
    rows = db.execute("SELECT * FROM mail ORDER BY id").fetchall()
    if not rows:
        return
    outbox = data_dir / "outbox"
    outbox.mkdir(exist_ok=True)
    for row in rows:
        message = {
            "to": row["recipient"],
            "subject": row["subject"],
            "body": row["body"],
            "kind": row["kind"],
        }
        # Write elsewhere and rename, so a reader never sees half a message.
        partial = data_dir / "mail.partial"
        partial.write_text(json.dumps(message, indent=2), encoding="utf-8")
        os.replace(partial, outbox / f"{row['id']:08d}.json")
        db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
