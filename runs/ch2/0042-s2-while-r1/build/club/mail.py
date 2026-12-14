"""Outgoing email: queued in the database, then written to DATA_DIR/outbox/."""
import json
import os


def queue(conn, to, kind, subject, body, reply_to=None):
    message = {"to": to, "kind": kind, "subject": subject, "body": body}
    if reply_to:
        message["reply_to"] = reply_to
    conn.execute("INSERT INTO outbox (message) VALUES (?)", (json.dumps(message),))


def deliver(conn, data_dir):
    """Write every queued message. Safe to repeat if interrupted."""
    folder = data_dir / "outbox"
    folder.mkdir(exist_ok=True)
    for row in conn.execute("SELECT id, message FROM outbox ORDER BY id").fetchall():
        partial = data_dir / "outbox.partial"
        partial.write_text(row["message"], encoding="utf-8")
        os.replace(partial, folder / f"{row['id']:08d}.json")  # never seen half-written
        conn.execute("DELETE FROM outbox WHERE id = ?", (row["id"],))
