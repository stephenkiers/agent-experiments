"""Outgoing mail. Messages are queued in the database with the change that caused
them, then written to DATA_DIR/outbox/ once that change is committed."""

import json
import os


def queue(db, to, kind, subject, body):
    db.execute(
        "INSERT INTO outbox (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
        (to, subject, body, kind),
    )


def to_member(db, member, kind, subject, body):
    """Removed members get no mail."""
    if member["active"]:
        queue(db, member["email"], kind, subject, f"Hello {member['name']},\n\n{body}\n")


def flush(database, data_dir):
    folder = os.path.join(data_dir, "outbox")
    os.makedirs(folder, exist_ok=True)
    with database.transaction() as db:
        for row in db.execute("SELECT * FROM outbox ORDER BY id").fetchall():
            path = os.path.join(folder, f"{row['id']:08d}-{row['kind']}.json")
            message = {"to": row["recipient"], "subject": row["subject"],
                       "body": row["body"], "kind": row["kind"]}
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(message, f, ensure_ascii=False, indent=2)
            os.replace(path + ".tmp", path)
            db.execute("DELETE FROM outbox WHERE id = ?", (row["id"],))
