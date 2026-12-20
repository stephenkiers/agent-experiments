"""Writing emails from the templates, queueing them and delivering them."""
import importlib
import json
import os
import secrets
import string
import threading

from .core import HOUR, iso

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

SIGN_OFF = "\n\nThe walking club"
WHEN_WHERE = "\n\nWhen: $starts_at\nMeeting point: $meeting_point"

# The standard wording, used if a file in templates/ is missing or broken.
STANDARD = {
    "login": ("Your login link",
              "Hello $name,\n\nOpen this link to log in:\n$link"),
    "welcome": ("Welcome to the walking club",
                "Hello $name,\n\nYou have been added as a member. To log in, ask for a login link with this email address."),
    "going": ("You're going: $trip_title",
              "Hello $name,\n\nYou have a place on $trip_title." + WHEN_WHERE),
    "waiting": ("Waiting list: $trip_title",
                "Hello $name,\n\nYou are number $position on the waiting list for $trip_title." + WHEN_WHERE),
    "guest_added": ("Guest added: $trip_title",
                    "Hello $name,\n\nYour guest has been added to your booking for $trip_title." + WHEN_WHERE),
    "guest_removed": ("Guest removed: $trip_title",
                      "Hello $name,\n\nYour guest has been removed from your booking for $trip_title. Your own booking stays." + WHEN_WHERE),
    "dropped_out": ("You've dropped out: $trip_title",
                    "Hello $name,\n\nYou are no longer signed up for $trip_title on $starts_at."),
    "promoted": ("You have a place: $trip_title",
                 "Hello $name,\n\nGood news: you now have a place on $trip_title." + WHEN_WHERE
                 + "\n\nIf you can't come, please drop out so someone else can go."),
    "place_offered": ("A place is free: $trip_title",
                      "Hello $name,\n\nA place has come free on $trip_title. It goes to the first person to accept it: log in and accept the place on this trip, or reply to this email." + WHEN_WHERE),
    "place_taken": ("The place has gone: $trip_title",
                    "Hello $name,\n\nThe free place on $trip_title ($starts_at) is no longer available, so please don't come unless you hear that you have a place. You are still on the waiting list."),
    "time_changed": ("New time: $trip_title",
                     "Hello $name,\n\n$trip_title has moved.\n\nOld time: $old_starts_at\nNew time: $starts_at\nMeeting point: $meeting_point\n\nYour booking or place in the queue is unchanged."),
    "cancelled": ("Cancelled: $trip_title",
                  "Hello $name,\n\n$trip_title on $starts_at has been cancelled.\n\nReason: $reason"),
    "reopened": ("Back on: $trip_title",
                 "Hello $name,\n\n$trip_title on $starts_at is back on." + WHEN_WHERE
                 + "\n\nYour booking or place on the waiting list is as it was before the trip was cancelled. If you can't come, please drop out."),
    "reminder": ("Reminder: $trip_title",
                 "Hello $name,\n\nA reminder that you are going on $trip_title." + WHEN_WHERE
                 + "\n\nIf you can't come, please drop out: log in and choose to drop out of this trip, or reply to this email."),
    "contact_news": ("Trip news: $trip_title",
                     "Hello $name,\n\n$news\n\nTrip: $trip_title, $starts_at"),
    "empty_place": ("Empty place: $trip_title",
                    "Hello $name,\n\n$news\n\nTrip: $trip_title, $starts_at"),
}
STANDARD = {kind: (subject, body + SIGN_OFF + "\n") for kind, (subject, body) in STANDARD.items()}

PLACEHOLDERS = ("name", "trip_title", "starts_at", "old_starts_at", "meeting_point",
                "link", "position", "reason", "member_name", "news")
# A rewording that loses one of these would make the email useless.
REQUIRED = {"login": "link", "contact_news": "news", "empty_place": "news"}


class Mailer:
    def __init__(self, app, sender_module):
        self.app = app
        self.send = None
        if sender_module:
            self.send = importlib.import_module(sender_module).send
            if not callable(self.send):
                raise TypeError(f"{sender_module}.send is not a function")
        self.outbox = os.path.join(app.data_dir, "outbox")
        os.makedirs(self.outbox, exist_ok=True)
        self.delivering = threading.Lock()
        self.wake = threading.Event()

    # --- writing and queueing (call inside a transaction) ---

    def render(self, kind, values):
        values = {**dict.fromkeys(PLACEHOLDERS, ""), **values}
        try:
            with open(os.path.join(TEMPLATE_DIR, f"{kind}.txt"), encoding="utf-8-sig") as f:
                first, blank, body = (f.read().split("\n", 2) + ["", ""])[:3]
            if not first.startswith("Subject:") or blank.strip() or not body.strip():
                raise ValueError("needs a 'Subject:' line, a blank line, then the message")
            needed = REQUIRED.get(kind)
            if needed and f"${needed}" not in body and f"${{{needed}}}" not in body:
                raise ValueError(f"the message must contain ${needed}")
            subject = first[len("Subject:"):].strip()
            return (string.Template(subject).substitute(values),
                    string.Template(body).substitute(values))
        except (OSError, ValueError, KeyError) as e:
            self.app.log_error(f"templates/{kind}.txt is unusable, standard wording sent instead: {e!r}")
            subject, body = STANDARD[kind]
            return (string.Template(subject).substitute(values),
                    string.Template(body).substitute(values))

    def reply_to(self, trip_id):
        emails = []
        if trip_id is not None:
            emails = [r["email"] for r in self.app.db.execute(
                "SELECT m.email FROM contacts c JOIN members m ON m.id=c.member_id "
                "WHERE c.trip_id=? ORDER BY m.id", (trip_id,))]
        club = self.app.config["club_contact"]
        return emails or ([club] if club else [])

    def queue(self, kind, member=None, trip=None, to=None, **values):
        """Queue one email, to a member or (for the club contact) to a bare address."""
        if member is not None:
            to = member["email"]
            values.setdefault("name", member["name"])
        if not to:
            return
        trip_id = starts_at = None
        if trip is not None:
            trip_id, starts_at = trip["id"], trip["starts_at"]
            values.setdefault("trip_title", trip["title"])
            values.setdefault("starts_at", self.app.format_time(starts_at))
            values.setdefault("meeting_point", trip["meeting_point"] or "to be confirmed")
        subject, body = self.render(kind, values)
        message = {"to": to, "subject": " ".join(subject.split()), "body": body,
                   "kind": kind, "reply_to": self.reply_to(trip_id)}
        self.app.db.execute(
            "INSERT INTO mail (message, kind, member_id, trip_id, trip_starts_at) VALUES (?,?,?,?,?)",
            (json.dumps(message), kind, member["id"] if member is not None else None,
             trip_id, starts_at))

    def withdraw(self, kind, trip_id):
        """Drop a trip's unsent emails of one kind, once later news has overtaken them.
        Emails already given up on stay, as a record of what failed."""
        self.app.db.execute("DELETE FROM mail WHERE kind=? AND trip_id=? AND gave_up=0",
                            (kind, trip_id))

    def readdress(self, member_id, email):
        """Send a member's waiting mail to their corrected address, and try it again now.
        Emails already given up on stay as they were, as a record of what failed."""
        rows = self.app.db.execute("SELECT id, message FROM mail WHERE member_id=? AND gave_up=0",
                                   (member_id,)).fetchall()
        for row in rows:
            message = json.loads(row["message"])
            if message["to"] != email:
                message["to"] = email
                self.app.db.execute("UPDATE mail SET message=?, next_attempt_at=0 WHERE id=?",
                                    (json.dumps(message), row["id"]))

    # --- delivering (call outside any transaction) ---

    def dispatch(self):
        """Called after each change. The outbox is quick, so it is written before we reply;
        a real mail service may be slow, so it is left to the background thread."""
        if self.send is not None:
            self.wake.set()
            return
        try:
            self.flush()
        except Exception:  # the change is already saved; mail stays queued
            self.app.log_error("mail delivery failed", with_traceback=True)

    def run(self):
        while True:
            self.wake.wait(0.5)
            self.wake.clear()
            try:
                self.flush()
            except Exception:
                self.app.log_error("mail delivery failed", with_traceback=True)

    def flush(self):
        """Try every email that is due."""
        with self.delivering:
            with self.app.lock:
                due = self.app.db.execute(
                    "SELECT id FROM mail WHERE gave_up=0 AND next_attempt_at<=? ORDER BY id",
                    (self.app.now(),)).fetchall()
            for row in due:
                self._deliver(row["id"])

    def _deliver(self, mail_id):
        app = self.app
        with app.transaction() as db:
            row = db.execute("SELECT * FROM mail WHERE id=?", (mail_id,)).fetchone()
            if row is None:
                return
            if self._out_of_date(row):
                db.execute("DELETE FROM mail WHERE id=?", (mail_id,))
                # Someone who drops out before their reminder left, then rejoins, still needs one.
                # (After a time change the record belongs to the new reminder, so leave it.)
                if row["kind"] == "reminder" and app.trip(row["trip_id"])["starts_at"] == row["trip_starts_at"]:
                    db.execute("DELETE FROM reminders WHERE trip_id=? AND member_id=?",
                               (row["trip_id"], row["member_id"]))
                return
        message = json.loads(row["message"])
        try:
            (self.send or self._write_to_outbox)(message)
        except Exception as e:
            self._failed(row, e)
            return
        with app.transaction() as db:
            db.execute("DELETE FROM mail WHERE id=?", (mail_id,))

    def _out_of_date(self, row):
        """Reminders and offers are pointless once things have moved on."""
        if row["kind"] not in ("reminder", "place_offered"):
            return False
        trip = self.app.trip(row["trip_id"])
        if trip["cancelled"] or trip["starts_at"] <= self.app.now() or trip["starts_at"] != row["trip_starts_at"]:
            return True
        booking = self.app.db.execute("SELECT * FROM bookings WHERE trip_id=? AND member_id=?",
                                      (row["trip_id"], row["member_id"])).fetchone()
        if booking is None:
            return True
        return booking["status"] != "going" if row["kind"] == "reminder" else not booking["offered"]

    def _failed(self, row, error):
        app = self.app
        now = app.now()
        attempts = row["attempts"] + 1
        first = row["first_failed_at"] if row["first_failed_at"] is not None else now
        deadline = first + app.config["mail_retry_hours"] * HOUR
        wait = min(60 * 2 ** min(attempts - 1, 10), 4 * HOUR)
        with app.transaction() as db:
            db.execute("UPDATE mail SET attempts=?, first_failed_at=?, next_attempt_at=?, "
                       "last_error=?, gave_up=? WHERE id=?",
                       (attempts, first, min(now + wait, deadline), f"{type(error).__name__}: {error}",
                        now >= deadline, row["id"]))
        app.log_error(f"email {row['id']} ({row['kind']}) not sent, attempt {attempts}: {error!r}")

    def _write_to_outbox(self, message):
        name = f"{secrets.token_hex(8)}.json"
        partial = os.path.join(self.app.data_dir, f".{name}.partial")
        with open(partial, "w", encoding="utf-8") as f:
            json.dump(message, f, ensure_ascii=False, indent=2)
        os.replace(partial, os.path.join(self.outbox, name))

    def failures(self):
        rows = self.app.db.execute("SELECT * FROM mail WHERE attempts>0 ORDER BY id").fetchall()
        result = []
        for row in rows:
            message = json.loads(row["message"])
            result.append({"to": message["to"], "subject": message["subject"], "kind": row["kind"],
                           "attempts": row["attempts"], "first_failed_at": iso(row["first_failed_at"]),
                           "last_error": row["last_error"], "retrying": not row["gave_up"]})
        return result
