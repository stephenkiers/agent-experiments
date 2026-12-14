"""What one request or timer tick needs: storage, the time and the settings."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from .config import Config
from .errors import NotFound
from .models import Action, Booking, Member
from .store import Store


@dataclass(frozen=True)
class Context:
    store: Store
    now: dt.datetime
    config: Config

    def current_member(self, member_id: int) -> Member:
        """A member who has not been removed. Raises NotFound."""
        member = self.store.member(member_id)
        if not member or not member.active:
            raise NotFound("There is no such member.")
        return member

    def holder(self, booking: Booking) -> Member:
        """Whose booking it is, removed or not."""
        member = self.store.member(booking.member_id)
        assert member is not None  # bookings always belong to a member
        return member

    def record(self, actor: Member | None, action: Action, trip_id: int | None = None,
               member_id: int | None = None, **detail: object) -> None:
        """Add a line to the log organisers read at GET /log."""
        self.store.add_log(self.now, actor.id if actor else None, action,
                           trip_id, member_id, detail)
