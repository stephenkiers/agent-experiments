"""Outgoing mail: wording from templates/, a queue in the database, and a swappable sender."""
import importlib
import json
import os
import re
import secrets
import threading
import time
from datetime import timedelta

from . import clock

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "templates")
SIGN_OFF = "\nThe walking club\n"


def _template(subject, body):
    return f"Subject: {subject}\n\nHello {{name}},\n\n{body}\n{SIGN_OFF}"


# The original wording, used whenever the file in templates/ is missing or broken.
DEFAULTS = {
    "login": _template("Your login link", "Use this link to log in:\n\n{link}\n\n"
                       "If you did not ask for it, you can ignore this email."),
    "welcome": _template("Welcome to the walking club", "You can now sign up for trips. To log "
                         "in, open the club's login page and enter this email address. We will "
                         "email you a link."),
    "signed_up": _template("You have a place: {trip_title}",
                           "You have a place on {trip_title}, {trip_time}."),
    "waiting": _template("Waiting list: {trip_title}", "You are on the waiting list for "
                         "{trip_title}, {trip_time}. You are number {position}."),
    "dropped_out": _template("You have dropped out: {trip_title}",
                             "You are no longer signed up for {trip_title}, {trip_time}."),
    "promoted": _template("A place for you: {trip_title}", "A place has come free and it is "
                          "yours: {trip_title}, {trip_time}. If you cannot come, please log in, "
                          "open the trip and drop out."),
    "offer": _template("Place free, first to accept: {trip_title}", "A place is free on "
                       "{trip_title}, {trip_time}. Everyone waiting has been told, and the first "
                       "to accept gets it: log in, open the trip and choose Accept.\n\nIf you "
                       "have booked a guest and only one place is left when you accept, you get "
                       "the place and your guest is taken off the booking."),
    "guest_changed": _template("Your guest: {trip_title}", "Your booking for {trip_title}, "
                               "{trip_time}, has changed. Guest: {guest_name}."),
    "time_changed": _template("New time: {trip_title}", "{trip_title} has moved from "
                              "{old_time} to {trip_time}. You keep your place or your spot on "
                              "the waiting list. If you cannot come, log in and drop out."),
    "cancelled": _template("Cancelled: {trip_title}",
                           "{trip_title}, {trip_time}, has been cancelled."),
    "reopened": _template("Back on: {trip_title}", "{trip_title}, {trip_time}, is back on. Your "
                          "place or your spot on the waiting list is as it was before. If you "
                          "cannot come, log in, open the trip and drop out."),
    "reminder": _template("Reminder: {trip_title}", "You have a place on {trip_title}, "
                          "{trip_time}.\n\nIf you can no longer come, please drop out so that "
                          "someone else can go: log in, open the trip and choose Drop out."),
    "late_dropout": _template("Late drop-out: {trip_title}", "{dropped_name} has dropped out of "
                              "{trip_title}, {trip_time}.\n\nWaiting now:\n{waiting_list}\n\n"
                              "You may want to phone people."),
}

_TRIP = {"name", "trip_title", "trip_time"}
PLACEHOLDERS = {
    "login": {"name", "link"},
    "welcome": {"name"},
    "signed_up": _TRIP | {"guest_name"},
    "waiting": _TRIP | {"guest_name", "position"},
    "dropped_out": _TRIP,
    "promoted": _TRIP | {"guest_name"},
    "offer": _TRIP,
    "guest_changed": _TRIP | {"guest_name"},
    "time_changed": _TRIP | {"old_time"},
    "cancelled": _TRIP,
    "reopened": _TRIP,
    "reminder": _TRIP | {"guest_name"},
    "late_dropout": _TRIP | {"dropped_name", "waiting_list"},
}
REQUIRED = {"login": {"link"}}


def parse_template(kind, text):
    """Split a template into (subject, body), raising ValueError if it cannot be used."""
    lines = text.replace("\r\n", "\n").split("\n")
    if len(lines) < 3 or not lines[0].startswith("Subject:") or lines[1].strip():
        raise ValueError("it must be a 'Subject:' line, a blank line, then the message")
    subject, body = lines[0][len("Subject:"):].strip(), "\n".join(lines[2:])
    used = set(re.findall(r"\{(\w+)\}", subject + body))
    if used - PLACEHOLDERS[kind]:
        raise ValueError(f"unknown placeholder {{{min(used - PLACEHOLDERS[kind])}}}")
    if REQUIRED.get(kind, set()) - used:
        raise ValueError("the {link} placeholder is missing")
    if re.search(r"[{}]", re.sub(r"\{\w+\}", "", subject + body)):
        raise ValueError("there is a stray { or }")
    if not subject or not body.strip():
        raise ValueError("the subject or message is empty")
    return subject, body


def outbox_sender(data_dir):
    folder = os.path.join(data_dir, "outbox")
    os.makedirs(folder, exist_ok=True)

    def send(message):
        # Write elsewhere and rename, so nobody ever reads half a file.
        part = os.path.join(data_dir, "outbox.part")
        with open(part, "w", encoding="utf-8") as f:
            json.dump(message, f, indent=2)
        # Numbered in sending order; the random tail keeps a rebuilt database from overwriting.
        number = f"{time.time_ns():020d}-{secrets.token_hex(3)}"
        os.replace(part, os.path.join(folder, number + ".json"))

    return send


class Mailer:
    def __init__(self, data_dir, db, config, now, log):
        self.db, self.config, self.now, self.log = db, config, now, log
        name = os.environ.get("MAIL_SENDER")
        if name:
            self.send = importlib.import_module(name).send
        else:
            self.send = outbox_sender(data_dir)
        self.sending = threading.Lock()
        self.signal = threading.Condition()
        self.requested = self.done = 0
        self.stopping = False
        self.thread = None

    # Queueing: called inside the caller's database transaction.

    def render(self, kind, values):
        try:
            with open(os.path.join(TEMPLATE_DIR, kind + ".txt"), encoding="utf-8-sig") as f:
                subject, body = parse_template(kind, f.read())
        except (OSError, ValueError) as error:
            self.log(f"templates/{kind}.txt not used, sending the original wording: {error}")
            subject, body = parse_template(kind, DEFAULTS[kind])

        def fill(text):
            return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), "")), text)

        return fill(subject), fill(body)

    def queue(self, kind, to, values, reply_to, trip_id=None, member_id=None):
        subject, body = self.render(kind, values)
        message = {"to": to, "subject": subject, "body": body, "kind": kind,
                   "reply_to": reply_to}
        self.db.run("INSERT INTO mail (message, kind, trip_id, member_id) VALUES (?,?,?,?)",
                    json.dumps(message), kind, trip_id, member_id)

    def withdraw(self, kinds=None, trip_id=None, member_id=None):
        """Stop unsent mail that is no longer true. Failed ones stay on the failures list."""
        where, values = ["1"], []
        if kinds:
            where.append(f"kind IN ({','.join('?' * len(kinds))})")
            values += kinds
        for column, value in (("trip_id", trip_id), ("member_id", member_id)):
            if value is not None:
                where.append(f"{column} = ?")
                values.append(value)
        where = " AND ".join(where)
        self.db.run(f"DELETE FROM mail WHERE attempts = 0 AND {where}", *values)
        self.db.run(f"UPDATE mail SET retrying = 0 WHERE {where}", *values)

    def readdress(self, member_id, to):
        """Send what is still to be sent to a member to their new address."""
        for row in self.db.all("SELECT id, message FROM mail WHERE member_id = ? AND retrying",
                               member_id):
            message = dict(json.loads(row["message"]), to=to)
            self.db.run("UPDATE mail SET message = ? WHERE id = ?",
                        json.dumps(message), row["id"])

    # Sending: never while holding the database lock, so a slow mail service blocks nobody.

    def deliver(self):
        with self.sending:
            now = self.now()
            limit = timedelta(hours=self.config["mail_retry_hours"])
            with self.db.transaction():
                self.db.run("UPDATE mail SET retrying = 0 WHERE retrying AND "
                            "first_failed_at <= ?", clock.stamp(now - limit))
                due = [row["id"] for row in self.db.all(
                    "SELECT id FROM mail WHERE retrying AND (next_try_at IS NULL OR "
                    "next_try_at <= ?) ORDER BY id", clock.stamp(now))]
            for mail_id in due:
                self._attempt(mail_id, now)

    def _attempt(self, mail_id, now):
        with self.db.lock:
            row = self.db.one("SELECT message FROM mail WHERE id = ? AND retrying", mail_id)
        if row is None:
            return
        message = json.loads(row["message"])
        try:
            self.send(message)
        except Exception as error:
            self.log(f"mail {mail_id} ({message['kind']}) failed: {error!r}")
            retry = now + timedelta(minutes=self.config["mail_retry_minutes"])
            with self.db.transaction():
                self.db.run(
                    "UPDATE mail SET attempts = attempts + 1, error = ?, last_tried_at = ?, "
                    "first_failed_at = COALESCE(first_failed_at, ?), next_try_at = ? "
                    "WHERE id = ?", str(error) or type(error).__name__, clock.stamp(now),
                    clock.stamp(now), clock.stamp(retry), mail_id)
        else:
            with self.db.transaction():
                self.db.run("DELETE FROM mail WHERE id = ?", mail_id)

    def failures(self):
        rows = self.db.all("SELECT * FROM mail WHERE attempts > 0 ORDER BY id")
        result = []
        for row in rows:
            message = json.loads(row["message"])
            result.append({
                "id": row["id"], "to": message["to"], "subject": message["subject"],
                "kind": row["kind"], "first_failed_at": row["first_failed_at"],
                "last_tried_at": row["last_tried_at"], "attempts": row["attempts"],
                "error": row["error"], "retrying": bool(row["retrying"])})
        return result

    # The background sending thread (not used when App is driven directly, as in tests).

    def start(self):
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self):
        while not self.stopping:
            with self.signal:
                if self.requested == self.done:
                    self.signal.wait(0.5)
                target = self.requested
            try:
                self.deliver()
            except Exception as error:
                self.log(f"sending mail: {error!r}")
            with self.signal:
                self.done = target
                self.signal.notify_all()

    def flush(self):
        """Send what has just been queued, waiting at most a second for it."""
        if self.thread is None:
            self.deliver()
            return
        with self.signal:
            self.requested += 1
            ticket = self.requested
            self.signal.notify_all()
            self.signal.wait_for(lambda: self.done >= ticket, timeout=1.0)

    def stop(self):
        self.stopping = True
        if self.thread:
            self.thread.join(timeout=2)
