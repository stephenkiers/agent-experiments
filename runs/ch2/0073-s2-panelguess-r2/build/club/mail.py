"""Queuing and delivering mail.

To use a real mail service, write a class like OutboxSender and set MAIL_SENDER to
"your_module:YourClass". Nothing else needs to change.
"""
import importlib
import json
import logging
import os
import threading
import uuid

log = logging.getLogger("club.mail")

GIVE_UP_AFTER = 24 * 3600
LONGEST_GAP = 3600


class OutboxSender:
    """Writes each message as one JSON file in DATA_DIR/outbox/."""

    # True: quick and local, so deliver before answering the request. A sender that
    # talks to the network should leave this False and is run in the background.
    inline = True

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")

    def send(self, message, key):
        """Deliver or raise. `key` is stable across retries, so a repeat can be spotted."""
        os.makedirs(self.folder, exist_ok=True)
        path = os.path.join(self.folder, f"{key}.json")
        with open(path + ".tmp", "w", encoding="utf-8") as file:
            json.dump(message, file, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)


def load_sender(name, data_dir):
    if name == "outbox":
        return OutboxSender(data_dir)
    from .config import ConfigError

    module, _, class_name = name.partition(":")
    try:
        return getattr(importlib.import_module(module), class_name)(data_dir)
    except Exception as error:
        raise ConfigError(f"setting MAIL_SENDER cannot be loaded: {name!r} ({error})") from error


def enqueue(ctx, kind, message, *, member_id=None, about_id=None, trip_id=None, expires_at=None):
    cursor = ctx.run(
        "INSERT INTO mail (key, kind, message, member_id, about_id, trip_id, created_at,"
        " expires_at, next_attempt) VALUES ('', ?, ?, ?, ?, ?, ?, ?, ?)",
        kind, json.dumps(message), member_id, about_id, trip_id, ctx.now, expires_at, ctx.now,
    )
    key = f"{cursor.lastrowid:08d}-{uuid.uuid4().hex[:8]}"
    ctx.run("UPDATE mail SET key = ? WHERE id = ?", key, cursor.lastrowid)


def withdraw(ctx, *kinds, trip_id=None, member_id=None):
    """Drop unsent mail that no longer says something true."""
    sql = "UPDATE mail SET status = 'obsolete' WHERE status = 'pending'"
    sql += f" AND kind IN ({','.join('?' * len(kinds))})"
    values = list(kinds)
    for column, value in (("trip_id", trip_id), ("member_id", member_id)):
        if value is not None:
            sql += f" AND {column} = ?"
            values.append(value)
    ctx.run(sql, *values)


def readdress(ctx, member_id, address):
    """Point a member's unsent mail at their corrected address."""
    for row in ctx.all("SELECT id, message FROM mail WHERE status = 'pending' AND member_id = ?",
                       member_id):
        message = json.dumps({**json.loads(row["message"]), "to": address})
        ctx.run("UPDATE mail SET message = ? WHERE id = ?", message, row["id"])


def failures(ctx):
    """Mail that has failed at least once and has still not gone."""
    rows = ctx.all("SELECT * FROM mail WHERE attempts > 0 AND status != 'sent' ORDER BY id")
    states = {"pending": "retrying", "failed": "gave_up", "obsolete": "out_of_date"}
    return [
        {
            "id": row["id"],
            "to": json.loads(row["message"])["to"],
            "subject": json.loads(row["message"])["subject"],
            "kind": row["kind"],
            "created_at": row["created_at"],
            "attempts": row["attempts"],
            "state": states[row["status"]],
            "error": row["last_error"],
        }
        for row in rows
    ]


class Mailer:
    def __init__(self, app, sender):
        self.app = app
        self.sender = sender
        self.inline = getattr(sender, "inline", False)
        self._sending = threading.Lock()  # only one delivery run at a time

    def flush(self):
        """Try every message that is due. Never raises for a delivery failure."""
        with self._sending:
            with self.app.transaction() as ctx:
                ctx.run(
                    "UPDATE mail SET status = 'obsolete' WHERE status = 'pending'"
                    " AND expires_at <= ?", ctx.now,
                )
                due = ctx.all(
                    "SELECT * FROM mail WHERE status = 'pending' AND next_attempt <= ?"
                    " ORDER BY id", ctx.now,
                )
            for row in due:  # sent outside the transaction: a slow service blocks nobody
                self._deliver(row)

    def _deliver(self, row):
        error = None
        try:
            self.sender.send(json.loads(row["message"]), row["key"])
        except Exception as exception:
            error = f"{type(exception).__name__}: {exception}"
            log.warning("mail %s (%s) not sent: %s", row["id"], row["kind"], error)
        with self.app.transaction() as ctx:
            attempts = row["attempts"] + 1
            if error is None:
                ctx.run("UPDATE mail SET status = 'sent', attempts = ? WHERE id = ?",
                        attempts, row["id"])
                return
            retry_at = ctx.now + min(60 * 2 ** min(attempts - 1, 10), LONGEST_GAP)
            give_up = retry_at > row["created_at"] + GIVE_UP_AFTER
            # The status may have become 'obsolete' while we were sending; keep that.
            ctx.run(
                "UPDATE mail SET attempts = ?, next_attempt = ?, last_error = ?,"
                " status = CASE WHEN status = 'pending' AND ? THEN 'failed' ELSE status END"
                " WHERE id = ?",
                attempts, retry_at, error, give_up, row["id"],
            )
