"""Outgoing email: one JSON file per message in DATA_DIR/outbox/.

queue() records a message inside the caller's transaction, so an email is sent
if and only if the change it describes was saved. deliver() then writes files.
A real mail server would be plugged in at deliver().
"""
import json
import os
import secrets


def queue(conn, recipient, kind, subject, body):
    conn.execute(
        "INSERT INTO mail (filename, recipient, subject, body, kind) VALUES (?, ?, ?, ?, ?)",
        (f"{kind}-{secrets.token_hex(8)}.json", recipient, subject, body, kind),
    )


def deliver(db, data_dir):
    """Write every queued message to the outbox."""
    outbox = os.path.join(data_dir, "outbox")
    os.makedirs(outbox, exist_ok=True)
    with db.transaction() as conn:
        for row in conn.execute("SELECT * FROM mail ORDER BY id").fetchall():
            message = {
                "to": row["recipient"],
                "subject": row["subject"],
                "body": row["body"],
                "kind": row["kind"],
            }
            # Write elsewhere then rename, so no one sees half a message.
            partial = os.path.join(data_dir, "mail.partial")
            with open(partial, "w", encoding="utf-8") as handle:
                json.dump(message, handle)
            os.replace(partial, os.path.join(outbox, row["filename"]))
            conn.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
