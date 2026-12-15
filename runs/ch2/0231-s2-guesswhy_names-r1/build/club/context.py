"""What every service shares: data, settings, clock, mail, the audit log."""

import re

from .clock import format_time
from .errors import not_found


def normalise_email(address):
    """Addresses are compared ignoring case and spaces."""
    return re.sub(r"\s+", "", address).lower()


class Context:
    def __init__(self, store, config, clock, mailer):
        self.store = store
        self.config = config
        self.clock = clock
        self.mailer = mailer

    @property
    def data(self):
        return self.store.data

    def member(self, member_id):
        member = self.data["members"].get(str(member_id))
        if member is None:
            raise not_found("There is no member with that id.")
        return member

    def find_member_by_email(self, address):
        wanted = normalise_email(address)
        for member in self.data["members"].values():
            if normalise_email(member["email"]) == wanted:
                return member
        return None

    def record(self, action, by=None, member=None, trip_id=None):
        """Append to the audit log. `by` and `member` are member records (or None)."""
        self.data["log"].append({
            "at": format_time(self.clock.now()),
            "by": by["email"] if by else None,
            "action": action,
            "member": member["email"] if member else None,
            "trip_id": trip_id,
        })
