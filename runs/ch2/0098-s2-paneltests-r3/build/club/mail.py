"""Delivering queued mail, with retries.

To move to a real mail service, write a class with a `send(message)` method
that raises on failure, add it to SENDERS, and set MAIL_SENDER to its name.
"""
import json
import logging
import os
import secrets
import threading

log = logging.getLogger("club")

# Not worth sending once the trip has started.
_POINTLESS_AFTER_START = ("reminder", "offer", "place_open")


class OutboxSender:
    """Writes each email as a JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir, config):
        self.folder = os.path.join(data_dir, "outbox")

    def send(self, message):
        os.makedirs(self.folder, exist_ok=True)
        name = "%08d-%s" % (message["id"], secrets.token_hex(3))
        path = os.path.join(self.folder, name)
        content = {k: v for k, v in message.items() if k != "id"}
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(content, handle, ensure_ascii=False)
        os.replace(path + ".tmp", path + ".json")


SENDERS = {"outbox": OutboxSender}


class Mailer:
    def __init__(self, app, sender):
        self.app = app
        self.sender = sender
        self._lock = threading.Lock()

    def flush(self):
        """Sends everything due. Slow sending never holds up the database."""
        with self._lock:
            with self.app.work() as ctx:
                due = [self._message(ctx, row) for row in ctx.all(
                    "SELECT * FROM mail WHERE failed = 0 AND next_attempt <= ? ORDER BY id",
                    ctx.now)]
            for message, expired in due:
                error = "the trip started before it could be sent" if expired else None
                if not expired:
                    try:
                        self.sender.send(message)
                    except Exception as problem:  # any sender's failure is retried
                        error = str(problem) or type(problem).__name__
                with self.app.work() as ctx:
                    self._record(ctx, message["id"], error, expired)

    def _message(self, ctx, row):
        member = ctx.member(row["member_id"]) if row["member_id"] else None
        message = {"id": row["id"], "kind": row["kind"], "subject": row["subject"],
                   "body": row["body"], "to": member["email"] if member else row["address"]}
        expired = False
        replies = [ctx.club_contact()]
        if row["trip_id"]:
            trip = ctx.trip(row["trip_id"])
            expired = row["kind"] in _POINTLESS_AFTER_START and ctx.started(trip)
            replies = [c["email"] for c in ctx.contacts(trip["id"])] or replies
        message["reply_to"] = replies
        return message, expired

    def _record(self, ctx, mail_id, error, expired):
        row = ctx.one("SELECT * FROM mail WHERE id = ?", mail_id)
        if not row:
            return
        if error is None:
            ctx.run("DELETE FROM mail WHERE id = ?", mail_id)
            return
        attempts = row["attempts"] + 1
        give_up_at = row["created"] + ctx.config["mail_retry_hours"] * 3600
        failed = expired or ctx.now >= give_up_at
        wait = min(60 * 2 ** min(attempts - 1, 10), 3600)  # 1, 2, 4 ... 60 minutes
        ctx.run("UPDATE mail SET attempts = ?, failed = ?, error = ?, next_attempt = ? "
                "WHERE id = ?", attempts, int(failed), error,
                min(ctx.now + wait, give_up_at), mail_id)
        # The error text may hold an address, so it is kept out of the log file.
        log.warning("Mail %s (%s) %s on attempt %d", mail_id, row["kind"],
                    "given up" if failed else "not sent", attempts)


def failures(ctx):
    result = []
    for row in ctx.all("SELECT * FROM mail WHERE failed = 1 ORDER BY id"):
        member = ctx.member(row["member_id"]) if row["member_id"] else None
        result.append({
            "id": row["id"], "kind": row["kind"], "subject": row["subject"],
            "member_id": row["member_id"],
            "name": member["name"] if member else "Club contact",
            "email": member["email"] if member else row["address"],
            "created_at": ctx.local(row["created"]), "attempts": row["attempts"],
            "error": row["error"],
        })
    return result
