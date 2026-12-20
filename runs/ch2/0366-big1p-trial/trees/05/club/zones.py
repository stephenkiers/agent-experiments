"""Members' own time zones: which names are known, and which zone a member's times are in."""

from __future__ import annotations

from datetime import tzinfo
from functools import lru_cache
from zoneinfo import ZoneInfo, available_timezones

from .records import Member
from .settings import ClubSettings


@lru_cache(maxsize=None)
def _known_names() -> frozenset[str]:
    # An exact list: `ZoneInfo` alone also takes wrong capitals on some filesystems.
    return frozenset(available_timezones() - {"localtime", "Factory"})


def is_known(name: str) -> bool:
    return name in _known_names()


def member_zone(member: Member | None, settings: ClubSettings) -> tzinfo:
    """The member's own zone, or else the club's."""
    if member is not None and member.timezone:
        return ZoneInfo(member.timezone)
    return settings.zone
