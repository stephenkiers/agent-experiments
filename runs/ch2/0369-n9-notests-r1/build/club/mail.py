"""Delivers queued mail in the background, retrying failures for 24 hours."""
import importlib
import logging
import threading

from .clock import parse_time

RETRY_MINUTES = (1, 5, 15, 60)  # then hourly
GIVE_UP_HOURS = 24


def load_sender(module_name):
    module = importlib.import_module(module_name or "club.outbox")
    if not callable(getattr(module, "send", None)):
        raise ImportError("%s has no send(message) function" % module_name)
    return module.send


class Mailer:
    def __init__(self, contexts, send):
        self.contexts = contexts
        self.send = send
        self.state = threading.Condition()
        self.requested = self.completed = 0

    def start(self):
        threading.Thread(target=self._run, name="mailer", daemon=True).start()

    def wake(self, wait=0):
        """Ask for a delivery pass, optionally waiting up to `wait` seconds for it."""
        with self.state:
            self.requested += 1
            ticket = self.requested
            self.state.notify_all()
            if wait:
                self.state.wait_for(lambda: self.completed >= ticket, timeout=wait)

    def _run(self):
        while True:
            with self.state:
                self.state.wait_for(lambda: self.requested > self.completed)
                ticket = self.requested
            try:
                self.deliver_due()
            except Exception:
                logging.exception("mail delivery failed")
            with self.state:
                self.completed = ticket
                self.state.notify_all()

    def deliver_due(self):
        with self.contexts() as ctx:
            due = [row["id"] for row in ctx.all(
                "SELECT id FROM mail WHERE gave_up=0 AND next_try_at<=? ORDER BY id", ctx.now)]
        for mail_id in due:
            self._deliver(mail_id)

    def _deliver(self, mail_id):
        with self.contexts() as ctx:
            row = ctx.one("SELECT * FROM mail WHERE id=? AND gave_up=0", mail_id)
            if not row:
                return  # Withdrawn since the pass began.
            if row["trip_id"] and ctx.one("SELECT 1 FROM trips WHERE id=? AND starts_at<=?",
                                          row["trip_id"], ctx.now):
                # Too late to be any use. Failed mail stays on the failures list.
                if row["first_failed_at"]:
                    ctx.run("UPDATE mail SET gave_up=1 WHERE id=?", mail_id)
                else:
                    ctx.run("DELETE FROM mail WHERE id=?", mail_id)
                return
            message = {
                "id": "%08d-%s" % (row["id"], row["uid"]),
                "to": row["to_address"],
                "subject": row["subject"],
                "body": row["body"],
                "kind": row["kind"],
                "reply_to": reply_to(ctx, row["trip_id"]),
            }
        try:
            self.send(message)  # Outside the transaction: it may be slow.
        except Exception as error:
            self._failed(mail_id, error)
        else:
            with self.contexts() as ctx:
                ctx.run("DELETE FROM mail WHERE id=?", mail_id)

    def _failed(self, mail_id, error):
        with self.contexts() as ctx:
            row = ctx.one("SELECT * FROM mail WHERE id=?", mail_id)
            if not row:
                return
            attempts = row["attempts"] + 1
            first = row["first_failed_at"] or ctx.now
            give_up = (ctx.moment - parse_time(first)).total_seconds() >= GIVE_UP_HOURS * 3600
            delay = RETRY_MINUTES[min(attempts, len(RETRY_MINUTES)) - 1]
            reason = ("%s: %s" % (type(error).__name__, error))[:500]
            ctx.run("UPDATE mail SET attempts=?, first_failed_at=?, last_error=?, next_try_at=?,"
                    " gave_up=? WHERE id=?",
                    attempts, first, reason, ctx.later(minutes=delay), int(give_up), mail_id)
        # No address here: errors.log isn't cleared when someone is erased.
        logging.error("could not send mail %d (attempt %d): %s",
                      mail_id, attempts, type(error).__name__)


def reply_to(ctx, trip_id):
    """A trip's contacts; failing that, or for other mail, the club address."""
    addresses = [row["email"] for row in ctx.all(
        "SELECT m.email FROM trip_contacts c JOIN members m ON m.id=c.member_id"
        " WHERE c.trip_id=? AND m.active=1 ORDER BY m.id", trip_id)]
    club = ctx.settings["club_contact"]
    return addresses or ([club] if club else [])


def failures(ctx):
    return [{
        "id": row["id"], "to": row["to_address"], "subject": row["subject"], "kind": row["kind"],
        "first_failed_at": row["first_failed_at"], "attempts": row["attempts"],
        "last_error": row["last_error"], "retrying": not row["gave_up"],
    } for row in ctx.all("SELECT * FROM mail WHERE first_failed_at IS NOT NULL ORDER BY id")]
