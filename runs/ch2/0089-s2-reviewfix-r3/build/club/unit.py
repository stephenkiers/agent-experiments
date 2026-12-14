"""What every rule needs: an open transaction, the settings, the time and who is acting."""
from dataclasses import dataclass
from datetime import datetime
from typing import Mapping, Optional

from .models import LogAction, Member
from .settings import Settings
from .store import Repository


@dataclass(frozen=True)
class Unit:
    """One transaction's worth of work. Only valid inside App.transaction()."""
    repo: Repository
    settings: Settings
    now: datetime
    organiser_email: str          # ORGANISER_EMAIL
    actor: Optional[Member] = None  # None when the service acts by itself

    def record(self, action: LogAction, trip_id: Optional[int] = None,
               member_id: Optional[int] = None,
               detail: Optional[Mapping[str, object]] = None) -> None:
        """Add a line to the history that organisers read at GET /log."""
        self.repo.add_log(self.now, self.actor.id if self.actor else None, action, trip_id,
                          member_id, dict(detail or {}))

    def club_contact(self) -> str:
        """The configured address, or else that of someone who is an organiser today."""
        if self.settings.club_contact:
            return self.settings.club_contact
        named = self.repo.member_by_email(self.organiser_email)
        if named and named.active and named.organiser:
            return named.email
        stand_in = self.repo.first_organiser()
        return stand_in.email if stand_in else ""
