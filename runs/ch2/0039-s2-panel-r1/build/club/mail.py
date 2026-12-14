"""Writing, queueing and sending email.

A message is saved in the same transaction as the change it reports, then sent
afterwards. If sending fails the change still stands and the message is retried.

The sender is chosen by the MAIL_SENDER environment variable:
  outbox (default)      one JSON file per message in DATA_DIR/outbox/
  some.module:factory   factory(data_dir) must return a callable send(message),
                        which raises an exception if the message was not sent
"""
import importlib
import json
import os
import re
import string
import sys
import threading
import uuid
from datetime import timedelta

from . import clock

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
KINDS = (
    "login", "reminder", "promoted", "place_offered", "signed_up", "dropped",
    "trip_changed", "trip_cancelled", "organiser_notice",
)
# Minutes to wait after the 1st, 2nd, ... failure; the last one then repeats.
RETRY_MINUTES = (1, 5, 15, 60)


def outbox_sender(data_dir):
    folder = os.path.join(data_dir, "outbox")
    os.makedirs(folder, exist_ok=True)

    def send(message):
        os.makedirs(folder, exist_ok=True)
        content = {k: v for k, v in message.items() if k != "id"}
        # The name comes from the message, so sending it again overwrites the
        # same file rather than producing a second email.
        path = os.path.join(folder, message["id"] + ".json")
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(content, handle, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)

    return send


def load_sender(name, data_dir):
    if name in ("", "outbox"):
        return outbox_sender(data_dir)
    module_name, _, factory = name.partition(":")
    if not factory:
        raise ValueError(f"MAIL_SENDER must be 'outbox' or 'module:factory', not {name!r}")
    return getattr(importlib.import_module(module_name), factory)(data_dir)


def render(kind, values):
    """Fill in templates/<kind>.txt. Its first line is 'Subject: ...'."""
    try:
        with open(os.path.join(TEMPLATE_DIR, kind + ".txt"), encoding="utf-8-sig") as handle:
            text = handle.read()
    except (OSError, UnicodeError) as error:
        # A broken template must not lose a sign-up or a login link.
        print(f"error: template {kind}.txt cannot be read: {error}", file=sys.stderr)
        details = "\n".join(f"{key}: {value}" for key, value in values.items() if value)
        text = f"Subject: Message from your walking club\n\n{details}\n"
    first, _, rest = text.partition("\n")
    if first.lower().startswith("subject:"):
        subject, body = first[len("subject:"):], rest
    else:
        subject, body = "Message from your walking club", text
    # safe_substitute leaves a mistyped $name in place instead of failing.
    subject = string.Template(subject.strip()).safe_substitute(values)
    body = string.Template(body).safe_substitute(values)
    # Optional parts such as $reason may be empty; close up the gap they leave.
    body = re.sub(r"\n{3,}", "\n\n", body).strip("\n")
    return " ".join(subject.split()), body + "\n"


def queue(ctx, kind, member, values, trip_id=None, reply_to=None, expires_at=None):
    values = {"name": member["name"], **values}
    subject, body = render(kind, values)
    ctx.run(
        "INSERT INTO mail (uid, kind, to_addr, member_id, trip_id, subject, body, reply_to,"
        " created_at, expires_at, next_attempt_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        uuid.uuid4().hex, kind, member["email"], member["id"], trip_id, subject, body,
        json.dumps(reply_to) if reply_to else None, ctx.now, expires_at, ctx.now,
    )


def withdraw(ctx, member_id=None, trip_id=None, kinds=None):
    """Stop unsent messages that are no longer true."""
    clauses, args = ["status = 'pending'"], []
    if member_id is not None:
        clauses.append("member_id = ?")
        args.append(member_id)
    if trip_id is not None:
        clauses.append("trip_id = ?")
        args.append(trip_id)
    if kinds:
        clauses.append(f"kind IN ({','.join('?' * len(kinds))})")
        args.extend(kinds)
    ctx.run(f"UPDATE mail SET status = 'withdrawn' WHERE {' AND '.join(clauses)}", *args)


class Dispatcher:
    """Sends queued mail on its own thread, so a slow mail service holds nobody up."""

    def __init__(self, database, clock_, config, send):
        self.database, self.clock, self.config, self.send = database, clock_, config, send
        self._state = threading.Condition()
        self._asked = self._done = 0

    def start(self):
        threading.Thread(target=self._run, name="mail", daemon=True).start()

    def kick(self, wait=0.0):
        """Ask for a pass over the queue, and wait up to `wait` seconds for it."""
        with self._state:
            self._asked += 1
            wanted = self._asked
            self._state.notify_all()
            self._state.wait_for(lambda: self._done >= wanted, timeout=wait)

    def _run(self):
        while True:
            with self._state:
                self._state.wait_for(lambda: self._asked > self._done, timeout=0.5)
                serving = self._asked
            try:
                self.send_due()
            except Exception as error:  # the thread must survive
                print(f"error: mail queue: {error!r}", file=sys.stderr)
            with self._state:
                self._done = serving
                self._state.notify_all()

    def send_due(self):
        now = clock.iso(self.clock.now())
        with self.database.transaction() as db:
            due = [row["id"] for row in db.execute(
                "SELECT id FROM mail WHERE status = 'pending' AND next_attempt_at <= ?"
                " ORDER BY id", (now,))]
        for mail_id in due:
            self._send_one(mail_id)

    def _send_one(self, mail_id):
        moment = self.clock.now()
        with self.database.transaction() as db:
            row = db.execute("SELECT * FROM mail WHERE id = ?", (mail_id,)).fetchone()
            if row["status"] != "pending":
                return
            if row["expires_at"] and row["expires_at"] <= clock.iso(moment):
                db.execute(
                    "UPDATE mail SET status = 'gave_up', last_error ="
                    " coalesce(last_error, 'too late to send') WHERE id = ?", (mail_id,))
                return
        message = {
            "id": f"{row['id']:08d}-{row['uid']}",
            "to": row["to_addr"],
            "subject": row["subject"],
            "body": row["body"],
            "kind": row["kind"],
        }
        if row["reply_to"]:
            message["reply_to"] = json.loads(row["reply_to"])
        try:
            self.send(message)
        except Exception as error:
            self._failed(row, moment, error)
            return
        with self.database.transaction() as db:
            # Sent login links are not worth keeping.
            db.execute(
                "UPDATE mail SET status = 'sent', body = CASE kind WHEN 'login' THEN ''"
                " ELSE body END WHERE id = ?", (mail_id,))

    def _failed(self, row, moment, error):
        print(f"error: mail {row['id']} ({row['kind']}) not sent: {error!r}", file=sys.stderr)
        attempts = row["attempts"] + 1
        wait = RETRY_MINUTES[min(attempts, len(RETRY_MINUTES)) - 1]
        limit = timedelta(hours=self.config.load()["mail_retry_hours"])
        status = "gave_up" if moment - clock.parse(row["created_at"]) >= limit else "pending"
        with self.database.transaction() as db:
            db.execute(
                "UPDATE mail SET attempts = ?, last_error = ?, next_attempt_at = ?,"
                " status = CASE status WHEN 'pending' THEN ? ELSE status END WHERE id = ?",
                (attempts, str(error)[:500] or type(error).__name__,
                 clock.iso(moment + timedelta(minutes=wait)), status, row["id"]))


def failures(ctx):
    """Messages that have failed and still have not gone. Bodies are never shown."""
    rows = ctx.all(
        "SELECT * FROM mail WHERE status != 'sent' AND last_error IS NOT NULL ORDER BY id DESC")
    return [{
        "to": row["to_addr"],
        "subject": row["subject"],
        "kind": row["kind"],
        "member_id": row["member_id"],
        "trip_id": row["trip_id"],
        "created_at": row["created_at"],
        "created_at_local": ctx.settings.short(clock.parse(row["created_at"])),
        "attempts": row["attempts"],
        "error": row["last_error"],
        "retrying": row["status"] == "pending",
    } for row in rows]
