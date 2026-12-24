"""Who belongs to the club. Only organisers add members; nobody registers themselves.

Addresses are compared trimmed and ignoring case, and two members never share one.
"""

from __future__ import annotations

from datetime import tzinfo
from zoneinfo import ZoneInfo

from .records import ClubRecord, Member
from .refusals import Refusal, bad_request


def same_address(email: str) -> str:
    """The form an address is compared in."""
    email = email.strip()
    return email.lower()


def find_member_by_address(record: ClubRecord, email: str) -> Member | None:
    wanted = same_address(email)
    for member in record.members.values():
        if member.active and same_address(member.email) == wanted:
            return member
    return None


def check_time_zone(value: object) -> str | None:
    """A member's time zone as given in a request: a known zone name, or None. Raises Refusal."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("The time zone must be written as text, such as Asia/Bishkek, or be null.",
                          "timezone_not_text")
    try:
        if not value or value != value.strip():
            raise ValueError(value)
        ZoneInfo(value)
    except Exception:
        raise bad_request(f"We do not know a time zone called {value.strip() or 'that'}. "
                          "Please use a name such as Asia/Bishkek.", "timezone_bad")
    return value


def member_zone(member: Member | None, club_zone: tzinfo) -> tzinfo:
    """The zone whose calendar a member's dates are read on: their own, else the club's."""
    if member is not None and member.timezone:
        try:
            return ZoneInfo(member.timezone)
        except Exception:
            pass
    return club_zone


def add_member(record: ClubRecord, email: str, name: str, phone: str, organiser: bool,
               timezone: str | None = None) -> Member:
    email = email.strip()
    if "@" not in email:
        raise bad_request("Please give an email address for the new member.", "email_required")
    if not name.strip():
        raise bad_request("Please give a name for the new member.", "name_required")
    if find_member_by_address(record, email):
        raise Refusal(409, "Another member already uses that email address.", "email_taken")
    member = Member(record.next_member_id(), email, name.strip(), phone.strip(), organiser,
                    timezone=timezone)
    record.members[member.id] = member
    return member


def change_member(record: ClubRecord, member: Member, email: str | None, name: str | None,
                  phone: str | None, timezone: str | None, change_zone: bool) -> bool:
    """Apply checked new details to a member. Returns True when the email address changed.

    Everything is checked before anything is changed.
    """
    if email is not None:
        if "@" not in email:
            raise bad_request("Please give a valid email address.", "email_required")
        other = find_member_by_address(record, email)
        if other is not None and other.id != member.id:
            raise Refusal(409, "Another member already uses that email address.", "email_taken")
    if name is not None and not name:
        raise bad_request("Please give a name for the member.", "name_required")
    address_changed = email is not None and email != member.email
    if email is not None:
        member.email = email
    if name is not None:
        member.name = name
    if phone is not None:
        member.phone = phone
    if change_zone:
        member.timezone = timezone
    return address_changed


def ensure_first_organiser(record: ClubRecord, email: str | None) -> None:
    """The organiser named by `ORGANISER_EMAIL` exists from the first start only.

    Once the club has any members the address is never added again, so an organiser who has
    changed their address is not brought back under the old one.
    """
    if not email or record.members:
        return
    if any(same_address(member.email) == same_address(email) for member in record.members.values()):
        return  # they were removed from the club; leave them removed
    member = Member(record.next_member_id(), email, email.split("@")[0].strip() or "Organiser", "", True)
    record.members[member.id] = member


def active_organiser(record: ClubRecord, member_id: int) -> Member | None:
    member = record.member(member_id)
    if member and member.active and member.organiser:
        return member
    return None
