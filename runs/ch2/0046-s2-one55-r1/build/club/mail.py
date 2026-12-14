"""Outgoing mail: queued in the database, then written to DATA_DIR/outbox/."""

import json
import os


def queue(ctx, to, subject, body, kind, reply_to=None):
    message = {
        "to": to,
        "subject": subject,
        "body": body,
        "kind": kind,
        "reply_to": reply_to or [ctx.settings.club_contact],
    }
    ctx.run("INSERT INTO mail (content) VALUES (?)", json.dumps(message))


def deliver(store, settings):
    """Write every queued message.

    The file name comes from the queue id, so a crash between writing and
    marking as delivered rewrites the same file instead of sending twice.
    """
    outbox = settings.data_dir / "outbox"
    with store.lock:
        pending = store.db.execute(
            "SELECT id, content FROM mail WHERE NOT delivered ORDER BY id").fetchall()
        if not pending:
            return
        outbox.mkdir(exist_ok=True)
        for row in pending:
            partial = outbox / f".{row['id']:08d}.partial"
            partial.write_text(row["content"], encoding="utf-8")
            os.replace(partial, outbox / f"{row['id']:08d}.json")
            store.db.execute("UPDATE mail SET delivered = 1 WHERE id = ?", (row["id"],))
