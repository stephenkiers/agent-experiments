"""Outgoing mail: wording, queueing, sending and retrying.

Mail is first queued in the ``mail`` table inside the same transaction as the
change that caused it. It is then sent straight after the transaction commits
(and retried later by the background worker if sending failed). This way a
sign-up never fails because mail is down, and mail is never lost on a crash.

How mail leaves the building is chosen by ``MAIL_SENDER``:

* unset: each message is written as a JSON file in ``DATA_DIR/outbox/``;
* the name of an importable Python module with a ``send(message)`` function,
  where ``message`` is the dict that would have gone to the outbox. Raising an
  exception means "not sent"; it will be retried.

The wording of each kind of mail is in ``templates/<kind>.txt``: the first
line is ``Subject: ...``, the rest is the body. Placeholders such as
``{name}`` are filled in. If a template is missing or broken, the standard
wording below is used instead and the problem is written to the log.
"""

import datetime as dt
import importlib
import json
import logging
import os
import re

from .clock import format_time, parse_time

log = logging.getLogger("club.mail")

PLACEHOLDERS = {
    "name", "title", "starts_at", "status", "position", "guest_name", "link",
    "dropout_instructions", "member_name",
}

DROPOUT_INSTRUCTIONS = (
    "If you can no longer come, please drop out on the club's trips page as soon as you can, "
    "so your place can go to someone on the waiting list. If you can't do that, reply to this "
    "email and an organiser will do it for you."
)

# The standard wording. templates/*.txt ship with the same text.
DEFAULT_TEMPLATES = {
    "login": """Subject: Your login link for the walking club
Hello {name},

Here is your link to log in to the club's trip bookings:

{link}

You can use it more than once until it expires. If you didn't ask for it, you can ignore this email.
""",
    "reminder": """Subject: Reminder: {title}, {starts_at}
Hello {name},

This is a reminder that {status} on {title}, which starts {starts_at}.

{dropout_instructions}
""",
    "signup": """Subject: You're going: {title}
Hello {name},

You're booked: {status} on {title}, which starts {starts_at}.

{dropout_instructions}
""",
    "waiting": """Subject: Waiting list: {title}
Hello {name},

{title} ({starts_at}) is full, so {status}. You are number {position} on the waiting list.
We'll email you if a place comes up.
""",
    "promoted": """Subject: You have a place: {title}
Hello {name},

Good news: {status} on {title}, which starts {starts_at}.

{dropout_instructions}
""",
    "offer": """Subject: A place is free: {title}
Hello {name},

A place has come up on {title}, which starts {starts_at}. Because the trip is so close, it goes
to the first person on the waiting list to accept it. If you'd like it, accept it on the club's
trips page now. If someone else accepts first, you stay on the waiting list.
""",
    "dropout": """Subject: You've dropped out: {title}
Hello {name},

{status} on {title} ({starts_at}). If this is a mistake, sign up again or reply to this email.
""",
    "guest": """Subject: Your guest on {title}
Hello {name},

Your booking on {title} ({starts_at}) has changed: {status}.
""",
    "time_changed": """Subject: New time for {title}
Hello {name},

{title} now starts {starts_at}. You keep your booking: {status}.

{dropout_instructions}
""",
    "cancelled": """Subject: Cancelled: {title}
Hello {name},

Sorry, {title} ({starts_at}) has been cancelled. Reply to this email if you have any questions.
""",
    "contact_notice": """Subject: Booking change on {title}
Hello {name},

{member_name} {status} on {title}, which starts {starts_at}. You may want to check that
everyone who needs to know has heard.
""",
}

KINDS = tuple(DEFAULT_TEMPLATES)

_PLACEHOLDER = re.compile(r"\{(\w*)\}")


class TemplateError(Exception):
    pass


def parse_template(text):
    """Split a template into (subject, body). Raises TemplateError if broken."""
    first, _, body = text.partition("\n")
    if not first.startswith("Subject:"):
        raise TemplateError("the first line must start with 'Subject:'")
    subject = first[len("Subject:"):].strip()
    if not subject:
        raise TemplateError("the subject is empty")
    body = body.lstrip("\n")
    if not body.strip():
        raise TemplateError("the body is empty")
    unknown = {m for m in _PLACEHOLDER.findall(text) if m not in PLACEHOLDERS}
    if unknown:
        raise TemplateError("unknown placeholder(s): " + ", ".join("{%s}" % u for u in sorted(unknown)))
    return subject, body


def fill(text, values):
    return _PLACEHOLDER.sub(lambda m: str(values.get(m.group(1), "")), text)


def load_templates(directory):
    """Read templates/<kind>.txt, falling back to the standard wording."""
    templates = {}
    for kind in KINDS:
        path = os.path.join(directory, kind + ".txt")
        try:
            with open(path, encoding="utf-8") as f:
                templates[kind] = parse_template(f.read())
            continue
        except FileNotFoundError:
            log.warning("Template %s is missing; using the standard wording", path)
        except (OSError, UnicodeDecodeError, TemplateError) as e:
            log.error("Template %s is broken (%s); using the standard wording", path, e)
        templates[kind] = parse_template(DEFAULT_TEMPLATES[kind])
    return templates


# --- senders -----------------------------------------------------------------

class OutboxSender:
    """Writes each message as a JSON file in DATA_DIR/outbox/."""

    def __init__(self, directory):
        self.directory = directory
        os.makedirs(directory, exist_ok=True)

    def deliver(self, mail_id, message):
        name = "%08d-%s.json" % (mail_id, message["kind"])
        path = os.path.join(self.directory, name)
        tmp = os.path.join(self.directory, "." + name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(message, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)  # appears whole or not at all


class ModuleSender:
    """Hands each message to ``send(message)`` in the module named by MAIL_SENDER."""

    def __init__(self, module):
        self.module = module

    def deliver(self, mail_id, message):
        self.module.send(message)


def make_sender(mail_sender, data_dir):
    if not mail_sender or mail_sender == "outbox":
        return OutboxSender(os.path.join(data_dir, "outbox"))
    try:
        module = importlib.import_module(mail_sender)
    except Exception as e:
        raise ValueError(f"MAIL_SENDER module {mail_sender!r} cannot be imported: {e}")
    if not callable(getattr(module, "send", None)):
        raise ValueError(f"MAIL_SENDER module {mail_sender!r} has no send(message) function")
    return ModuleSender(module)


# --- the queue ---------------------------------------------------------------

class Mailer:
    def __init__(self, settings, clock, templates, sender):
        self.settings = settings
        self.clock = clock
        self.templates = templates
        self.sender = sender

    def format_start(self, starts_at):
        """A trip time in club time, 24-hour, e.g. 'Saturday 1 May 2027 at 09:00'."""
        local = parse_time(starts_at).astimezone(self.settings.tz)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

    def queue(self, conn, to, kind, values, trip=None, reply_to=None, not_after=None):
        """Queue one message. Must be called inside the caller's transaction."""
        values = dict(values)
        values.setdefault("dropout_instructions", DROPOUT_INSTRUCTIONS)
        if trip is not None:
            values.setdefault("title", trip["title"])
            values.setdefault("starts_at", self.format_start(trip["starts_at"]))
        subject_t, body_t = self.templates[kind]
        try:
            subject, body = fill(subject_t, values), fill(body_t, values)
        except Exception as e:  # belt and braces: never lose a message to wording
            log.error("Template %s could not be filled (%s); using the standard wording", kind, e)
            subject_t, body_t = parse_template(DEFAULT_TEMPLATES[kind])
            subject, body = fill(subject_t, values), fill(body_t, values)
        now = self.clock.now_str()
        conn.execute(
            "INSERT INTO mail (to_addr, subject, body, kind, reply_to, trip_id, not_after,"
            " created_at, next_attempt_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (to, subject, body, kind, json.dumps(reply_to) if reply_to is not None else None,
             trip["id"] if trip is not None else None, not_after, now, now),
        )

    def deliver_pending(self, conn):
        """Try to send every message that is due. Call outside a transaction."""
        now = self.clock.now()
        now_s = format_time(now)
        rows = conn.execute(
            "SELECT m.*, t.cancelled AS trip_cancelled FROM mail m LEFT JOIN trips t ON t.id = m.trip_id"
            " WHERE m.status = 'pending' AND m.next_attempt_at <= ? ORDER BY m.id",
            (now_s,),
        ).fetchall()
        for row in rows:
            too_late = row["not_after"] is not None and now_s >= row["not_after"]
            if too_late or (row["kind"] in ("reminder", "offer") and row["trip_cancelled"]):
                conn.execute("UPDATE mail SET status = 'skipped' WHERE id = ?", (row["id"],))
                continue
            message = {"to": row["to_addr"], "subject": row["subject"],
                       "body": row["body"], "kind": row["kind"]}
            if row["reply_to"] is not None:
                message["reply_to"] = json.loads(row["reply_to"])
            try:
                self.sender.deliver(row["id"], message)
            except Exception as e:
                self._failed(conn, row, now, f"{type(e).__name__}: {e}")
                continue
            conn.execute("UPDATE mail SET status = 'sent', attempts = attempts + 1, last_error = NULL"
                         " WHERE id = ?", (row["id"],))

    def _failed(self, conn, row, now, error):
        attempts = row["attempts"] + 1
        give_up_at = parse_time(row["created_at"]) + dt.timedelta(hours=self.settings.mail_retry_hours)
        if now >= give_up_at:
            status, next_at = "failed", row["next_attempt_at"]
            log.error("Gave up sending %s mail %d to %s: %s", row["kind"], row["id"], row["to_addr"], error)
        else:
            delay = min(60 * 2 ** (attempts - 1), 3600)  # 1 min, 2, 4 ... up to an hour
            status, next_at = "pending", format_time(min(now + dt.timedelta(seconds=delay), give_up_at))
            log.warning("Could not send %s mail %d to %s (attempt %d): %s",
                        row["kind"], row["id"], row["to_addr"], attempts, error)
        conn.execute("UPDATE mail SET status = ?, attempts = ?, last_error = ?, next_attempt_at = ?"
                     " WHERE id = ?", (status, attempts, error, next_at, row["id"]))


def failure_rows(conn, include_login=True):
    sql = ("SELECT * FROM mail WHERE attempts > 0 AND status IN ('pending', 'failed', 'skipped')"
           " AND (status != 'skipped' OR last_error IS NOT NULL)")
    if not include_login:
        sql += " AND kind != 'login'"
    return conn.execute(sql + " ORDER BY id").fetchall()


def failure_view(row):
    return {
        "to": row["to_addr"],
        "subject": row["subject"],
        "kind": row["kind"],
        "created_at": row["created_at"],
        "attempts": row["attempts"],
        "last_error": row["last_error"],
        "gave_up": row["status"] != "pending",
    }
