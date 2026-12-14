"""Writing emails from templates, and getting them sent.

An email is first queued in the database, in the same transaction as the change it
reports, then delivered by the Postman. So a mail outage never loses a sign-up.
"""

import importlib
import json
import logging
import os
import re
import threading
import uuid

from .clock import readable
from .errors import StartupError

log = logging.getLogger("club")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EDITABLE = os.path.join(ROOT, "templates")
ORIGINALS = os.path.join(ROOT, "club", "original_templates")

TRIP = {"member_name", "trip_title", "trip_time", "description"}
WITH_GUEST = TRIP | {"guest_name"}
PLACEHOLDERS = {
    "login": {"member_name", "link"},
    "welcome": {"member_name"},
    "signed_up": WITH_GUEST,
    "waitlisted": WITH_GUEST | {"position"},
    "dropped_out": TRIP,
    "guest_changed": WITH_GUEST,
    "promoted": WITH_GUEST,
    "offer": WITH_GUEST | {"deadline"},
    "place_free": WITH_GUEST,
    "trip_changed": TRIP,
    "trip_cancelled": TRIP | {"reason"},
    "late_dropout": WITH_GUEST,  # to organisers; member_name is who gave up the place
    "reminder": WITH_GUEST,
}
PLACEHOLDER = re.compile(r"\{(\w+)\}")

RETRY_DELAYS = (60, 300, 900, 3600)  # seconds; the last one repeats
GIVE_UP_AFTER = 24 * 3600


def parse_template(text, allowed):
    """(subject, body) from a template file. Raises ValueError saying what is wrong."""
    lines = text.lstrip("﻿").splitlines()
    if len(lines) < 3 or not lines[0].startswith("Subject:") or lines[1].strip():
        raise ValueError("it needs a 'Subject: ...' line, a blank line, then the message")
    subject = lines[0][len("Subject:"):].strip()
    body = "\n".join(lines[2:]).strip()
    if not subject or not body:
        raise ValueError("the subject or the message is empty")
    for part in (subject, body):
        unknown = set(PLACEHOLDER.findall(part)) - allowed
        if unknown:
            raise ValueError(f"these can't be used in this email: {', '.join(sorted(unknown))}")
        if set("{}") & set(PLACEHOLDER.sub("", part)):
            raise ValueError("there is a { or } that isn't part of a placeholder")
    return subject, body


class Wording:
    def __init__(self):
        self._reported = {}

    def render(self, kind, values):
        subject, body = self._template(kind)

        def fill(text):
            return PLACEHOLDER.sub(lambda found: str(values[found[1]]), text)

        # An empty description or reason must not leave a big gap.
        return fill(subject), re.sub(r"\n{3,}", "\n\n", fill(body)).strip() + "\n"

    def _template(self, kind):
        name = f"{kind}.txt"
        try:
            with open(os.path.join(EDITABLE, name), encoding="utf-8") as handle:
                template = parse_template(handle.read(), PLACEHOLDERS[kind])
            self._reported.pop(kind, None)
            return template
        except (OSError, ValueError) as problem:
            if self._reported.get(kind) != str(problem):
                self._reported[kind] = str(problem)
                log.error("templates/%s can't be used, sending the original wording: %s", name, problem)
            with open(os.path.join(ORIGINALS, name), encoding="utf-8") as handle:
                return parse_template(handle.read(), PLACEHOLDERS[kind])


def contacts_of(tx, trip_id):
    return tx.all(
        "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? ORDER BY m.id", trip_id)


def queue(tx, kind, *, to, member_id, name, trip=None, expires_at=None, **values):
    """Write one email and queue it. `values` are any further placeholders."""
    club_contact = [tx.settings.club_contact] if tx.settings.club_contact else []
    reply_to = club_contact
    values["member_name"] = name
    if trip is not None:
        reply_to = [row["email"] for row in contacts_of(tx, trip["id"])] or club_contact
        values.update(
            trip_title=trip["title"],
            trip_time=readable(trip["starts_at"], tx.settings.zone),
            description=trip["description"],
        )
        # Nothing about a trip is worth sending once it has started.
        expires_at = min(filter(None, (expires_at, trip["starts_at"])))
    values["guest_name"] = values.get("guest_name") or "none"
    subject, body = tx.wording.render(kind, values)
    tx.run(
        "INSERT INTO mail (uid, recipient, subject, body, kind, reply_to, member_id, trip_id,"
        " expires_at, next_attempt_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        uuid.uuid4().hex, to, subject, body, kind, json.dumps(reply_to), member_id,
        trip["id"] if trip is not None else None, expires_at, tx.now,
    )


def load_sender(module_name, data_dir):
    """The function that sends one message: from the MAIL_SENDER module, else the outbox."""
    if not module_name:
        return outbox_sender(os.path.join(data_dir, "outbox"))
    try:
        return importlib.import_module(module_name).send
    except Exception as problem:
        raise StartupError(f"MAIL_SENDER={module_name} cannot be used: {problem}") from None


def outbox_sender(folder):
    os.makedirs(folder, exist_ok=True)

    def send(message):
        # The name is fixed per message, so sending again after a crash can't duplicate it.
        path = os.path.join(folder, f"{message['id']}.json")
        content = {key: message[key] for key in ("to", "subject", "body", "kind", "reply_to")}
        with open(path + ".part", "w", encoding="utf-8") as handle:
            json.dump(content, handle, ensure_ascii=False, indent=2)
        os.replace(path + ".part", path)

    return send


class Postman:
    """Delivers queued mail on its own thread, so a slow mail service blocks nothing else."""

    def __init__(self, club, send, *, wait_for_delivery):
        self._club = club
        self._send = send
        self._wait_for_delivery = wait_for_delivery
        self._condition = threading.Condition()
        self._requested = 0
        self._completed = 0

    def start(self):
        threading.Thread(target=self._run, name="postman", daemon=True).start()

    def wake(self):
        with self._condition:
            self._requested += 1
            self._condition.notify_all()
            return self._requested

    def deliver_soon(self):
        """After a request. Writing to the outbox is quick, so wait for it; a real mail
        service is not, and waiting would also hint at who is a member."""
        ticket = self.wake()
        if self._wait_for_delivery:
            with self._condition:
                self._condition.wait_for(lambda: self._completed >= ticket, timeout=2)

    def _run(self):
        while True:
            with self._condition:
                self._condition.wait_for(lambda: self._requested > self._completed)
                ticket = self._requested
            try:
                self.deliver_due()
            except Exception:
                log.exception("Delivering mail failed")
            with self._condition:
                self._completed = ticket
                self._condition.notify_all()

    def deliver_due(self):
        with self._club.transaction() as tx:
            due = [row["id"] for row in tx.all(
                "SELECT id FROM mail WHERE retrying = 1 AND next_attempt_at <= ? ORDER BY id", tx.now)]
        for mail_id in due:
            self._deliver(mail_id)

    def _deliver(self, mail_id):
        with self._club.transaction() as tx:
            row = tx.one("SELECT * FROM mail WHERE id = ? AND retrying = 1", mail_id)
            if row is None or self._discard_if_stale(tx, row):
                return
        message = {
            "id": f"{row['id']:08d}-{row['uid']}",
            "to": row["recipient"],
            "subject": row["subject"],
            "body": row["body"],
            "kind": row["kind"],
            "reply_to": json.loads(row["reply_to"]),
        }
        try:
            self._send(message)
        except Exception as problem:
            self._failed(mail_id, f"{type(problem).__name__}: {problem}")
        else:
            with self._club.transaction() as tx:
                tx.run("DELETE FROM mail WHERE id = ?", mail_id)

    def _failed(self, mail_id, error):
        log.error("Could not send mail %s: %s", mail_id, error)
        with self._club.transaction() as tx:
            row = tx.one("SELECT * FROM mail WHERE id = ?", mail_id)
            if row is None:
                return
            first = row["first_failed_at"] if row["first_failed_at"] is not None else tx.now
            delay = RETRY_DELAYS[min(row["attempts"], len(RETRY_DELAYS) - 1)]
            tx.run(
                "UPDATE mail SET attempts = attempts + 1, first_failed_at = ?, last_error = ?,"
                " next_attempt_at = ?, retrying = ? WHERE id = ?",
                first, error[:500], tx.now + delay, tx.now - first < GIVE_UP_AFTER, mail_id)

    def _discard_if_stale(self, tx, row):
        """Don't send news that is no longer true, e.g. a reminder after dropping out."""
        stale = row["expires_at"] is not None and tx.now >= row["expires_at"]
        if not stale and row["kind"] in ("reminder", "offer", "place_free"):
            current = tx.one(
                "SELECT b.*, t.starts_at, t.cancelled FROM bookings b JOIN trips t ON t.id = b.trip_id"
                " WHERE b.trip_id = ? AND b.member_id = ?", row["trip_id"], row["member_id"])
            stale = current is None or current["cancelled"] or not {
                "reminder": lambda: current["status"] == "going"
                and current["starts_at"] == row["expires_at"],
                "offer": lambda: current["offer_expires_at"] == row["expires_at"],
                "place_free": lambda: current["late_notified"],
            }[row["kind"]]()
            if stale and row["kind"] == "reminder":
                # It never went, so it is still owed if they get a place again.
                # Unless a newer reminder (for a new date) is on its way.
                tx.run(
                    "DELETE FROM reminders WHERE trip_id = ? AND member_id = ? AND NOT EXISTS"
                    " (SELECT 1 FROM mail WHERE kind = 'reminder' AND retrying = 1 AND id != ?"
                    "  AND trip_id = reminders.trip_id AND member_id = reminders.member_id)",
                    row["trip_id"], row["member_id"], row["id"])
        if not stale:
            return False
        if row["first_failed_at"] is None:
            tx.run("DELETE FROM mail WHERE id = ?", row["id"])
        else:  # organisers should still see that it failed
            tx.run("UPDATE mail SET retrying = 0 WHERE id = ?", row["id"])
        return True


def failures(tx):
    return tx.all("SELECT * FROM mail WHERE first_failed_at IS NOT NULL ORDER BY id")
