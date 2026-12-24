"""Members' own time zones: which names are acceptable, and the zone a member's dates are read in."""

from __future__ import annotations

from datetime import tzinfo
from zoneinfo import ZoneInfo

from .refusals import bad_request


def valid_zone_name(name: str) -> bool:
    if not name or name != name.strip():
        return False
    try:
        ZoneInfo(name)
    except Exception:  # unknown, malformed, a directory, no tz data...
        return False
    return True


def read_zone_choice(body: dict) -> str | None:
    """The `timezone` of a request body: a known zone name, or None for none. Absent means None."""
    value = body.get("timezone")
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("The time zone must be a name such as Europe/London, or null.", "timezone_not_text")
    if not valid_zone_name(value):
        raise bad_request(f"{value!r} is not a time zone we know. Please use a name such as Asia/Bishkek.",
                          "timezone_bad")
    return value


def zone_of(member, club_zone: tzinfo) -> tzinfo:
    """Where this member's calendar is: their own zone, else the club's."""
    if member is not None and member.timezone:
        return ZoneInfo(member.timezone)
    return club_zone
