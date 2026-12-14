"""Outgoing mail.

There is no mail server: each email becomes a JSON file in DATA_DIR/outbox/.
Mail is first saved in the database, in the same transaction as the change it
reports, and written out after that commits. A crash in between delays the mail
but does not lose it.
"""

import json
import logging
import os


def send(ctx, to, kind, subject, body):
    ctx.run("INSERT INTO mail (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
            to, subject, body, kind)


def flush(conn, data_dir):
    try:
        outbox = data_dir / "outbox"
        outbox.mkdir(exist_ok=True)
        for row in conn.execute("SELECT * FROM mail ORDER BY id").fetchall():
            message = {"to": row["recipient"], "subject": row["subject"],
                       "body": row["body"], "kind": row["kind"]}
            partial = data_dir / "mail.partial"
            partial.write_text(json.dumps(message, indent=2), encoding="utf-8")
            os.replace(partial, outbox / f"{row['id']:08d}.json")
            conn.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
    except OSError:
        logging.exception("Could not write mail; will try again")
