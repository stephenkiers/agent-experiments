"""Writing emails from the templates, queueing them, and getting them sent.

An email is queued in the same transaction as the change it reports, then sent
afterwards. So a change is never lost because the mail is down, and a queued
email survives a restart.
"""
import importlib
import json
import os
import secrets
import string
import threading
from datetime import timedelta
from pathlib import Path

from .common import format_time, local_text, log, parse_time

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates"                       # the secretary edits these
ORIGINALS = Path(__file__).parent / "original_templates"   # fallback wording

TRIP_FIELDS = {"member_name", "trip_title", "trip_time", "description", "guest_name"}
FIELDS = {
    "login": {"member_name", "link"},
    "welcome": {"member_name"},
    "signed_up": TRIP_FIELDS,
    "waitlisted": TRIP_FIELDS | {"position"},
    "dropped_out": TRIP_FIELDS,
    "guest_changed": TRIP_FIELDS,
    "promoted": TRIP_FIELDS,
    "offer": TRIP_FIELDS | {"deadline"},
    "place_free": TRIP_FIELDS | {"deadline"},
    "trip_changed": TRIP_FIELDS,
    "trip_cancelled": TRIP_FIELDS | {"reason"},
    "reopened": TRIP_FIELDS,
    "reminder": TRIP_FIELDS,
    "late_dropout": TRIP_FIELDS,
}

RETRY_MINUTES = (1, 5, 15, 30, 60)   # the last one repeats
RETRY_FOR = timedelta(hours=24)


def fill(text, kind, values):
    """Fill one template. Raises ValueError if the template is broken.

    A line whose placeholders are all empty is left out, so that "Guest:
    {guest_name}" disappears for someone without a guest.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines[0].startswith("Subject:") or len(lines) < 3 or lines[1].strip():
        raise ValueError("it must start with 'Subject: ...' and then a blank line")

    def fill_line(line):
        out, used = [], []
        for literal, field, spec, conversion in string.Formatter().parse(line):
            out.append(literal)
            if field is None:
                continue
            if field not in FIELDS[kind] or spec or conversion:
                raise ValueError(f"{{{field}}} cannot be used in this email")
            value = str(values.get(field, ""))
            used.append(value)
            out.append(value)
        if used and not any(used):
            return None
        return "".join(out)

    subject = fill_line(lines[0][len("Subject:"):].strip()) or ""
    subject = " ".join(subject.split())
    if not subject:
        raise ValueError("the subject is empty")
    body = [filled for filled in map(fill_line, lines[2:]) if filled is not None]
    if not "".join(body).strip():
        raise ValueError("the body is empty")
    return subject, "\n".join(body)


def render(kind, values):
    try:
        subject, body = fill((TEMPLATES / f"{kind}.txt").read_text(encoding="utf-8-sig"),
                             kind, values)
        # A login email without its link is no use to anyone.
        if kind == "login" and values["link"] not in body:
            raise ValueError("the body must contain {link}")
        return subject, body
    except (OSError, ValueError) as error:
        log.error("templates/%s.txt is broken (%s); sent the original wording", kind, error)
        return fill((ORIGINALS / f"{kind}.txt").read_text(encoding="utf-8"), kind, values)


def queue(work, kind, member, trip=None, **values):
    """Queue one email to a member as part of the current transaction."""
    values["member_name"] = member["name"]
    if trip is not None:
        values.update(trip_title=trip["title"], description=trip["description"],
                      trip_time=local_text(parse_time(trip["starts_at"]), work.config.zone))
    subject, body = render(kind, values)
    reply_to = []
    if trip is not None:
        reply_to = [row["email"] for row in work.conn.execute(
            "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id "
            "WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", (trip["id"],))]
    if not reply_to and work.config.club_contact:
        reply_to = [work.config.club_contact]
    work.conn.execute(
        "INSERT INTO mail (uid, recipient, subject, body, kind, reply_to, member_id, trip_id) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (secrets.token_hex(4), member["email"], subject, body, kind, json.dumps(reply_to),
         member["id"], trip["id"] if trip is not None else None))


class Outbox:
    """The default sender: one JSON file per email in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = Path(data_dir) / "outbox"
        self.folder.mkdir(parents=True, exist_ok=True)

    def write(self, name, message):
        # Written aside and renamed, so a reader never sees half a file. The name
        # is fixed per email, so sending again after a crash makes no duplicate.
        temporary = self.folder.parent / f".{name}.tmp"
        temporary.write_text(json.dumps(message, indent=2), encoding="utf-8")
        os.replace(temporary, self.folder / name)


def load_sender(module_name):
    """Import the MAIL_SENDER module and return its send function."""
    send = getattr(importlib.import_module(module_name), "send", None)
    if not callable(send):
        raise ImportError(f"{module_name} has no send(message) function")
    return send


class Mailer:
    def __init__(self, db, clock, data_dir, module_name=None):
        self.db = db
        self.clock = clock
        self.send = load_sender(module_name) if module_name else None
        self.outbox = None if self.send else Outbox(data_dir)
        self._sending = threading.Lock()
        self._wake = threading.Event()

    def kick(self):
        """Call after queueing. Files are written at once; a real mail service is
        left to the mail thread so that a slow one never holds up a request."""
        if self.send:
            self._wake.set()
        else:
            self.flush()

    def run(self, stop):
        while not stop.is_set():
            self._wake.wait(0.5)
            self._wake.clear()
            try:
                self.flush()
            except Exception:
                log.exception("sending mail failed")

    def flush(self):
        with self._sending:
            now = self.clock.now()
            with self.db.transaction() as conn:
                # No trip news once the trip has started.
                conn.execute(
                    "UPDATE mail SET gave_up = (first_failed_at IS NOT NULL), "
                    "done = (first_failed_at IS NULL) WHERE NOT done AND NOT gave_up AND "
                    "trip_id IN (SELECT id FROM trips WHERE starts_at <= ?)",
                    (format_time(now),))
                due = conn.execute(
                    "SELECT * FROM mail WHERE NOT done AND NOT gave_up AND "
                    "(next_attempt_at IS NULL OR next_attempt_at <= ?) ORDER BY id",
                    (format_time(now),)).fetchall()
            for row in due:
                self._deliver(row, now)

    def _deliver(self, row, now):
        message = {"to": row["recipient"], "subject": row["subject"], "body": row["body"],
                   "kind": row["kind"], "reply_to": json.loads(row["reply_to"])}
        try:
            if self.send:
                self.send(message)
            else:
                self.outbox.write(f"{row['id']:08d}-{row['uid']}.json", message)
        except Exception as error:
            self._failed(row, now, error)
        else:
            with self.db.transaction() as conn:
                conn.execute("UPDATE mail SET done = 1 WHERE id = ?", (row["id"],))

    def _failed(self, row, now, error):
        first = parse_time(row["first_failed_at"]) if row["first_failed_at"] else now
        wait = RETRY_MINUTES[min(row["attempts"], len(RETRY_MINUTES) - 1)]
        gave_up = now - first >= RETRY_FOR
        log.error("email %s (%s) could not be sent: %s", row["id"], row["kind"],
                  type(error).__name__)
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE mail SET attempts = attempts + 1, first_failed_at = ?, "
                "next_attempt_at = ?, last_error = ?, gave_up = ? WHERE id = ?",
                (format_time(first), format_time(now + timedelta(minutes=wait)),
                 f"{type(error).__name__}: {error}"[:500], gave_up, row["id"]))


def failures(work):
    rows = work.conn.execute(
        "SELECT * FROM mail WHERE NOT done AND first_failed_at IS NOT NULL ORDER BY id")
    return [{"id": r["id"], "to": r["recipient"], "subject": r["subject"], "kind": r["kind"],
             "first_failed_at": r["first_failed_at"], "attempts": r["attempts"],
             "last_error": r["last_error"], "retrying": not r["gave_up"]} for r in rows]
