"""Writing, queueing and delivering email.

An email is put in the `mail` table inside the same transaction as the change that caused it, and
delivered afterwards. So a change is never lost because mail is down, and nothing is forgotten in a
restart.
"""
import importlib
import json
import os
import string
import threading

from .settings import StartupError
from .times import HOUR
from .wording import STANDARD

PLACEHOLDERS = ("name", "trip_title", "starts_at", "old_starts_at", "meeting_point", "link",
                "position", "reason", "member_name", "news")
REQUIRED = {"login": "link"}    # a reworded login mail without the link would lock everyone out


def compose(templates_dir, kind, values, log_error):
    """(subject, body) from templates/<kind>.txt, or the standard wording if that is broken."""
    values = {name: values.get(name, "") for name in PLACEHOLDERS}
    path = templates_dir / f"{kind}.txt"
    try:
        text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        first, blank, body = (text.split("\n", 2) + ["", ""])[:3]
        if not first.startswith("Subject:") or blank.strip() or not body.strip():
            raise ValueError("it needs a 'Subject:' line, a blank line, then the message")
        needed = REQUIRED.get(kind)
        if needed and f"${needed}" not in body and f"${{{needed}}}" not in body:
            raise ValueError(f"it must include ${needed}")
        subject = string.Template(first[len("Subject:"):].strip()).substitute(values)
        body = string.Template(body).substitute(values)
    except (OSError, ValueError, KeyError) as problem:
        log_error(f"Template {path.name} not used, standard wording sent instead: {problem!r}")
        subject, body = (string.Template(part).substitute(values) for part in STANDARD[kind])
    return " ".join(subject.split()), body


class Outbox:
    """The default sender: one JSON file per email in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = data_dir / "outbox"
        self.scratch = data_dir / "outbox.tmp"
        self.folder.mkdir(exist_ok=True)

    def send(self, message, mail_id):
        # The name depends only on the mail's id, so sending again after a crash overwrites.
        self.scratch.write_text(json.dumps(message, indent=2), encoding="utf-8")
        os.replace(self.scratch, self.folder / f"{mail_id:08d}.json")


class Plugged:
    """The club's own mail module, named by MAIL_SENDER."""

    def __init__(self, module_name):
        try:
            self.function = importlib.import_module(module_name).send
            assert callable(self.function)
        except Exception as problem:
            raise StartupError(f"MAIL_SENDER {module_name!r} must be an importable module with "
                               f"send(message): {problem!r}")

    def send(self, message, mail_id):
        self.function(message)


class Mailer(threading.Thread):
    """Sends queued mail, away from the database lock so a slow mail service holds nobody up."""

    def __init__(self, db, clock, config, sender, log_error):
        super().__init__(daemon=True)
        self.db, self.clock, self.config = db, clock, config
        self.sender, self.log_error = sender, log_error
        self.wake = threading.Condition()
        self.asked = self.done = 0
        self.stopping = False

    def flush(self, wait):
        """Ask for queued mail to go now; optionally wait (briefly) until it has been tried."""
        with self.wake:
            self.asked += 1
            target = self.asked
            self.wake.notify_all()
            if wait:
                self.wake.wait_for(lambda: self.done >= target, timeout=2)

    def stop(self):
        with self.wake:
            self.stopping = True
            self.wake.notify_all()
        self.join(5)

    def run(self):
        while not self.stopping:
            with self.wake:
                if self.done >= self.asked:
                    self.wake.wait(0.2)
                target = self.asked
            try:
                self.send_due()
            except Exception as problem:
                self.log_error(f"Sending mail failed: {problem!r}")
            with self.wake:
                self.done = target
                self.wake.notify_all()

    def send_due(self):
        now = self.clock.now()
        with self.db.lock:
            ids = [row["id"] for row in self.db.conn.execute(
                "SELECT id FROM mail WHERE retrying=1 AND next_try<=? ORDER BY id", (now,))]
        for mail_id in ids:
            if self.stopping:
                return
            self.send_one(mail_id, now)

    def send_one(self, mail_id, now):
        retry_for = self.config["mail_retry_hours"] * HOUR
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM mail WHERE id=?", (mail_id,)).fetchone()
            if row is None:
                return
            if out_of_date(conn, row, now):
                if row["kind"] == "reminder":
                    # It never went, so one may be due again. Not if the trip has moved: the marker
                    # then belongs to the reminder for the new date.
                    conn.execute("DELETE FROM reminders WHERE trip_id=? AND member_id=? AND "
                                 "EXISTS (SELECT 1 FROM trips WHERE id=? AND starts_at=?)",
                                 (row["trip_id"], row["member_id"], row["trip_id"],
                                  row["starts_at"]))
                if row["attempts"]:
                    conn.execute("UPDATE mail SET retrying=0 WHERE id=?", (mail_id,))
                else:
                    conn.execute("DELETE FROM mail WHERE id=?", (mail_id,))
                return
            if row["attempts"] and now > row["first_failed_at"] + retry_for:
                conn.execute("UPDATE mail SET retrying=0 WHERE id=?", (mail_id,))
                return
        message = {"to": row["recipient"], "subject": row["subject"], "body": row["body"],
                   "kind": row["kind"], "reply_to": json.loads(row["reply_to"])}
        try:
            self.sender.send(message, mail_id)
        except Exception as problem:
            attempts = row["attempts"] + 1
            first = row["first_failed_at"] if row["attempts"] else now
            wait = min(60 * 2 ** min(attempts - 1, 10), 4 * HOUR)   # 1, 2, 4 ... minutes
            next_try = min(now + wait, first + retry_for)
            self.log_error(f"Mail {mail_id} ({row['kind']}) not sent: {problem!r}")
            with self.db.transaction() as conn:
                conn.execute("UPDATE mail SET attempts=?, first_failed_at=?, next_try=?, "
                             "last_error=?, retrying=? WHERE id=?",
                             (attempts, first, next_try, str(problem) or type(problem).__name__,
                              int(next_try > now), mail_id))
        else:
            with self.db.transaction() as conn:
                conn.execute("DELETE FROM mail WHERE id=?", (mail_id,))


def out_of_date(conn, row, now):
    """Some mail is pointless once the trip or the booking it was about has changed."""
    if row["kind"] == "reopened":
        trip = conn.execute("SELECT * FROM trips WHERE id=?", (row["trip_id"],)).fetchone()
        booked = conn.execute("SELECT 1 FROM bookings WHERE trip_id=? AND member_id=?",
                              (row["trip_id"], row["member_id"])).fetchone()
        return bool(trip["cancelled"] or now >= trip["starts_at"] or booked is None)
    if row["kind"] not in ("reminder", "place_offered"):
        return False
    trip = conn.execute("SELECT * FROM trips WHERE id=?", (row["trip_id"],)).fetchone()
    if trip["cancelled"] or now >= trip["starts_at"] or trip["starts_at"] != row["starts_at"]:
        return True
    booking = conn.execute("SELECT status FROM bookings WHERE trip_id=? AND member_id=?",
                           (row["trip_id"], row["member_id"])).fetchone()
    wanted = "going" if row["kind"] == "reminder" else "waiting"
    if booking is None or booking["status"] != wanted:
        return True
    if row["kind"] == "place_offered":
        taken = conn.execute("SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings "
                             "WHERE trip_id=? AND status='going'", (row["trip_id"],)).fetchone()[0]
        return taken >= trip["places"]
    return False
