"""The shared working context: state, settings, clock, mail, audit log, and the
transaction that makes every call all-or-nothing."""

import logging
import threading
from contextlib import contextmanager
from datetime import timedelta
from zoneinfo import ZoneInfo

from .errors import ApiError
from .timeutil import to_iso

log = logging.getLogger("club")


class Context:
    def __init__(self, store, config, clock, mailer_factory):
        self.store = store
        self.config = config
        self.clock = clock
        self.lock = threading.RLock()
        self.now = clock.now()
        self.cfg = config.get()
        self.mailer = mailer_factory(self)

    @property
    def state(self):
        return self.store.state

    # ---- transactions -------------------------------------------------
    @contextmanager
    def transaction(self):
        """One call at a time. Failure undoes everything the call changed."""
        with self.lock:
            self.now = self.clock.now()
            self.cfg = self.config.get()
            try:
                yield
                self.housekeeping()
                self.store.save_if_changed()
            except ApiError:
                self.store.rollback()
                raise
            except Exception:
                self.store.rollback()
                raise
            # Deliver after saving, so a queued mail is never lost.
            self.mailer.deliver_due()
            self.store.save_if_changed()

    def housekeeping(self):
        """Work that is due by the clock: reminders, expiry of old links and sessions."""
        from . import bookings  # local import: bookings uses Context types only by duck typing
        bookings.send_due_reminders(self)
        stamp = self.now.timestamp()
        st = self.state
        for table in ("tokens", "sessions"):
            for key in [k for k, v in st[table].items() if v["expires"] <= stamp]:
                del st[table][key]
        for email in list(st["link_requests"]):
            recent = [t for t in st["link_requests"][email] if t > stamp - 3600]
            if recent:
                st["link_requests"][email] = recent
            else:
                del st["link_requests"][email]

    # ---- helpers ------------------------------------------------------
    @property
    def tz(self):
        return ZoneInfo(self.cfg["timezone"])

    def local_text(self, dt):
        """A time as club time, YYYY-MM-DD HH:MM."""
        return dt.astimezone(self.tz).strftime("%Y-%m-%d %H:%M")

    def after(self, **delta):
        return self.now + timedelta(**delta)

    def record(self, action, by=None, member=None, trip=None):
        """Append to the audit log. `by` and `member` are member records (or None)."""
        self.state["log"].append({
            "at": to_iso(self.now),
            "by": by["email"] if by else "system",
            "action": action,
            "member": member["email"] if member else None,
            "trip_id": trip["id"] if trip else None,
        })

    def member(self, member_id):
        return self.state["members"].get(str(member_id))
