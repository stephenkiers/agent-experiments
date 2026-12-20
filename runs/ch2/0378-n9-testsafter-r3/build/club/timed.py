"""Work that happens because of the time: reminders, late offers and mail retries."""
import logging
import threading
from datetime import datetime, time, timedelta

from . import bookings, notices
from .clock import parse, stamp

TICK_SECONDS = 0.5
log = logging.getLogger("club")


def reminder_time(club, starts_at):
    zone = club.config["zone"]
    day = parse(starts_at).astimezone(zone).date() - timedelta(days=club.config["reminder_days"])
    return datetime.combine(day, time(club.config["reminder_hour"]), tzinfo=zone)


def run_due(club):
    """Queue whatever is due. Recording who was reminded in the same transaction as queuing
    the mail means each reminder goes exactly once, restarts included."""
    with club.db.transaction():
        upcoming = club.db.all("SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?",
                               stamp(club.clock.now()))
        for trip in upcoming:
            bookings.settle(club, trip)
            if club.clock.now() >= reminder_time(club, trip["starts_at"]):
                _remind(club, trip)


def _remind(club, trip):
    for booking in bookings.bookings(club, trip["id"], "going"):
        done = club.db.one(
            "SELECT 1 FROM reminders WHERE trip_id = ? AND member_id = ? AND starts_at = ?",
            trip["id"], booking["member_id"], trip["starts_at"])
        if not done:
            club.db.run("INSERT OR REPLACE INTO reminders VALUES (?, ?, ?)",
                        trip["id"], booking["member_id"], trip["starts_at"])
            notices.tell(club, "reminder", trip, booking, booking["guest_name"])


def start(club):
    """Start the background threads. Returns a function that stops them."""
    stop = threading.Event()

    def watch_clock():
        while not stop.is_set():
            try:
                run_due(club)
            except Exception:
                log.exception("Timed work failed")
            club.mail.wake.set()
            stop.wait(TICK_SECONDS)

    # Separate, so that a slow mail service does not hold up the clock.
    def send_mail():
        while not stop.is_set():
            club.mail.wake.wait()
            club.mail.wake.clear()
            try:
                club.mail.deliver_due()
            except Exception:
                log.exception("Sending mail failed")

    threads = [threading.Thread(target=f, daemon=True) for f in (watch_clock, send_mail)]
    for thread in threads:
        thread.start()

    def stop_all():
        stop.set()
        club.mail.wake.set()
        for thread in threads:
            thread.join(timeout=5)

    return stop_all
