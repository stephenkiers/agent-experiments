"""Writing emails from templates, queueing them, and sending them.

An email is queued in the same database transaction as the change it reports,
so it is never lost, and sent afterwards. A send that fails is retried at
growing intervals for 24 hours.

To use a real mail service, set MAIL_SENDER (environment variable, or
"mail_sender" in config.json) to "some.module:function". The function is called
as function(message, data_dir), where message has id, to, subject, body, kind
and sometimes reply_to. It must raise an exception if the mail was not sent,
and should time out rather than hang.
"""

import importlib
import json
import logging
import os
import uuid
from datetime import timedelta
from string import Template

from . import clock

log = logging.getLogger(__name__)

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
RETRY_FOR = timedelta(hours=24)
MAX_RETRY_GAP = timedelta(hours=4)


def outbox_sender(message, data_dir):
    """Write the email as one JSON file in DATA_DIR/outbox/."""
    outbox = os.path.join(data_dir, "outbox")
    os.makedirs(outbox, exist_ok=True)
    content = {k: v for k, v in message.items() if k != "id"}
    name = message["id"] + ".json"
    # Write then rename, so a reader never sees half a file and sending the
    # same message twice (after a crash) leaves only one.
    temporary = os.path.join(outbox, "." + name + ".tmp")
    with open(temporary, "w", encoding="utf-8") as f:
        json.dump(content, f, ensure_ascii=False, indent=2)
    os.replace(temporary, os.path.join(outbox, name))


def load_sender(setting):
    if setting == "outbox":
        return outbox_sender
    module, _, function = str(setting).partition(":")
    try:
        sender = getattr(importlib.import_module(module), function)
    except (ImportError, AttributeError, ValueError) as e:
        raise ValueError(f"MAIL_SENDER {setting!r} cannot be loaded: {e}")
    if not callable(sender):
        raise ValueError(f"MAIL_SENDER {setting!r} is not a function")
    return sender


def _read_template(filename):
    with open(os.path.join(TEMPLATE_DIR, filename), encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def phrase(key, **values):
    """A short optional sentence from templates/phrases.txt."""
    try:
        lines = _read_template("phrases.txt").splitlines()
    except OSError:
        lines = []
    for line in lines:
        name, separator, text = line.partition("=")
        if separator and name.strip() == key:
            return Template(text.strip()).safe_substitute(values)
    log.error("templates/phrases.txt has no line for %r", key)
    return ""


def render(kind, values):
    """Return (subject, body) from templates/<kind>.txt."""
    try:
        text = _read_template(kind + ".txt")
    except OSError:
        # A broken template must not stop sign-ups.
        log.exception("Cannot read the %s template", kind)
        text = "Subject: A message from your walking club\n\n" + "\n".join(
            str(v) for v in values.values() if v
        )
    first, _, rest = text.partition("\n")
    if first.lower().startswith("subject:"):
        subject, body = first[len("subject:"):], rest
    else:
        subject, body = "A message from your walking club", text
    subject = " ".join(Template(subject).safe_substitute(values).split())
    body = Template(body).safe_substitute(values)
    # A login email without its link would be useless.
    if kind == "login" and values["link"] not in body:
        body += "\n" + values["link"]
    # Optional sentences that were empty leave runs of blank lines.
    while "\n\n\n" in body:
        body = body.replace("\n\n\n", "\n\n")
    return subject, body.strip() + "\n"


def queue(ctx, kind, to, values, reply_to=None, trip_id=None, member_id=None):
    subject, body = render(kind, values)
    ctx.db.execute(
        "INSERT INTO mail (uid, recipient, subject, body, kind, reply_to, trip_id, member_id,"
        " created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (uuid.uuid4().hex[:12], to, subject, body, kind,
         json.dumps(reply_to) if reply_to else None, trip_id, member_id, clock.iso(ctx.now)),
    )


class Delivery:
    """Sends whatever is queued and due. Only one thread may call `run`."""

    def __init__(self, database, the_clock, sender, data_dir):
        self.database = database
        self.clock = the_clock
        self.sender = sender
        self.data_dir = data_dir

    def run(self):
        now = clock.iso(self.clock.now())
        with self.database.transaction() as db:
            due = [row["id"] for row in db.execute(
                "SELECT id FROM mail WHERE sent_at IS NULL AND gave_up = 0"
                " AND (next_attempt_at IS NULL OR next_attempt_at <= ?) ORDER BY id", (now,))]
        for mail_id in due:
            self._send(mail_id)

    def _send(self, mail_id):
        with self.database.transaction() as db:
            # It may have been withdrawn since we listed it.
            row = db.execute("SELECT * FROM mail WHERE id = ?", (mail_id,)).fetchone()
            if row is None:
                return
            if row["kind"] == "reminder":
                trip = db.execute(
                    "SELECT starts_at FROM trips WHERE id = ?", (row["trip_id"],)).fetchone()
                if trip["starts_at"] <= clock.iso(self.clock.now()):
                    db.execute("UPDATE mail SET gave_up = 1 WHERE id = ?", (mail_id,))
                    return
        message = {
            "id": f"{row['id']:08d}-{row['uid']}",
            "to": row["recipient"],
            "subject": row["subject"],
            "body": row["body"],
            "kind": row["kind"],
        }
        if row["reply_to"]:
            message["reply_to"] = json.loads(row["reply_to"])
        try:
            self.sender(message, self.data_dir)
        except Exception as e:
            log.error("Could not send mail %s (%s): %s", mail_id, row["kind"], e)
            self._record_failure(row, e)
        else:
            with self.database.transaction() as db:
                db.execute("UPDATE mail SET sent_at = ?, error = NULL WHERE id = ?",
                           (clock.iso(self.clock.now()), mail_id))

    def _record_failure(self, row, error):
        now = self.clock.now()
        deadline = clock.parse(row["created_at"]) + RETRY_FOR
        gap = min(timedelta(minutes=2 ** min(row["attempts"], 10)), MAX_RETRY_GAP)
        with self.database.transaction() as db:
            db.execute(
                "UPDATE mail SET attempts = attempts + 1, next_attempt_at = ?, gave_up = ?,"
                " error = ? WHERE id = ?",
                (clock.iso(min(now + gap, deadline)), int(now >= deadline),
                 f"{type(error).__name__}: {error}"[:300], row["id"]),
            )


def failures(ctx):
    """Mail that has failed and not since been sent. Bodies hold login links, so stay private."""
    rows = ctx.db.execute(
        "SELECT * FROM mail WHERE sent_at IS NULL AND error IS NOT NULL ORDER BY id")
    return [{
        "to": r["recipient"], "subject": r["subject"], "kind": r["kind"],
        "created_at": r["created_at"], "attempts": r["attempts"], "error": r["error"],
        "retrying": not r["gave_up"],
    } for r in rows]
