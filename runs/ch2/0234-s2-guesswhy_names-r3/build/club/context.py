"""Shared things every part of the service needs."""
import re

from .clock import format_utc

_EMAIL_SPACE = re.compile(r"\s+")


def normalise_email(text):
    return _EMAIL_SPACE.sub("", text).lower()


class Context:
    def __init__(self, config, store, clock):
        self.config = config
        self.store = store
        self.clock = clock
        self.mailer = None   # set once the mailer exists

    def now(self):
        return self.clock.now()

    # --- members -----------------------------------------------------------
    def member(self, member_id):
        for member in self.store.data["members"]:
            if member["id"] == member_id:
                return member
        return None

    def member_by_email(self, email):
        email = normalise_email(email)
        for member in self.store.data["members"]:
            if member["email"] == email:
                return member
        return None

    def active_organisers(self):
        return [m for m in self.store.data["members"] if m["active"] and m["organiser"]]

    # --- history -----------------------------------------------------------
    def log(self, action, by=None, member_id=None, trip_id=None):
        """Record who did what. `by` is a member dict, or None for the system."""
        target = self.member(member_id) if member_id else None
        self.store.data["log"].append({
            "at": format_utc(self.now()),
            "by": by["email"] if by else "system",
            "action": action,
            "member": target["email"] if target else None,
            "trip_id": trip_id,
        })
