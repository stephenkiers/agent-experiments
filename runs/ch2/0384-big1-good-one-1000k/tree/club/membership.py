"""Who belongs to the club. Only organisers add members; nobody registers themselves.

Addresses are compared trimmed and ignoring case, and two members never share one.
"""

from __future__ import annotations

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


def add_member(record: ClubRecord, email: str, name: str, phone: str, organiser: bool,
               timezone: str | None = None) -> Member:
    email = email.strip()
    if "@" not in email:
        raise bad_request("Please give an email address for the new member.", "email_required")
    if not name.strip():
        raise bad_request("Please give a name for the new member.", "name_required")
    if find_member_by_address(record, email):
        raise Refusal(409, "Another member already uses that email address.", "email_taken")
    member = Member(record.next_member_id(), email, name.strip(), phone.strip(), organiser, timezone=timezone)
    record.members[member.id] = member
    return member


def check_new_details(record: ClubRecord, member: Member, email: str | None, name: str | None) -> None:
    """The checks for correcting a member's details, the same as when one is added."""
    if email is not None:
        if "@" not in email:
            raise bad_request("Please give an email address for the member.", "email_required")
        other = find_member_by_address(record, email)
        if other is not None and other.id != member.id:
            raise Refusal(409, "Another member already uses that email address.", "email_taken")
    if name is not None and not name:
        raise bad_request("Please give a name for the member.", "name_required")


def move_address(record: ClubRecord, old: str, new: str) -> None:
    """Bunkmate requests name addresses; they follow a member to their new one."""
    old, new = same_address(old), same_address(new)
    for trip in record.trips.values():
        if trip.hut is None:
            continue
        for wanted in trip.hut.requests.values():
            wanted[:] = list(dict.fromkeys(new if address == old else address for address in wanted))


def ensure_first_organiser(record: ClubRecord, email: str | None) -> None:
    """The organiser named by `ORGANISER_EMAIL` exists from the first start."""
    if not email or find_member_by_address(record, email):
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
