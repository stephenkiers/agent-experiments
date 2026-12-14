"""What every piece of club work is given."""

from dataclasses import dataclass
from datetime import datetime

from club.config import ClubConfig
from club.errors import Refusal, Refused
from club.models import Member, Trip
from club.store import Transaction


@dataclass(frozen=True)
class Action:
    """One transaction, the settings, and a single reading of the clock."""

    tx: Transaction
    config: ClubConfig
    now: datetime

    def member(self, member_id: int) -> Member:
        """A member, active or not. Refused(NOT_FOUND) if there is none."""
        member = self.tx.member(member_id)
        if member is None:
            raise Refused(Refusal.NOT_FOUND, "no such member")
        return member

    def trip(self, trip_id: int) -> Trip:
        """Refused(NOT_FOUND) if there is no such trip."""
        trip = self.tx.trip(trip_id)
        if trip is None:
            raise Refused(Refusal.NOT_FOUND, "no such trip")
        return trip
