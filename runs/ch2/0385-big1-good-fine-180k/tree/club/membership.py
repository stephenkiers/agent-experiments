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
    member = Member(record.next_member_id(), email, name.strip(), phone.strip(), organiser,
                    timezone=timezone)
    record.members[member.id] = member
    return member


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


def change_member(record: ClubRecord, member: Member, changes: dict) -> None:
    """Apply already-read `changes` (any of name, phone, email, timezone) to a member.

    Everything is checked before anything is changed. Other members' bunkmate requests that name
    the old address follow the member to the new one, so their rooms are not affected.
    """
    if "email" in changes:
        email = changes["email"].strip()
        if "@" not in email:
            raise bad_request("Please give an email address for the member.", "email_required")
        other = find_member_by_address(record, email)
        if other is not None and other.id != member.id:
            raise Refusal(409, "Another member already uses that email address.", "email_taken")
    if "name" in changes and not changes["name"].strip():
        raise bad_request("Please give a name for the member.", "name_required")
    if "name" in changes:
        member.name = changes["name"].strip()
    if "phone" in changes:
        member.phone = changes["phone"].strip()
    if "timezone" in changes:
        member.timezone = changes["timezone"]
    if "email" in changes:
        old, new = same_address(member.email), same_address(email)
        member.email = email
        if old != new:
            for trip in record.trips.values():
                if trip.hut is None:
                    continue
                for asker, wanted in trip.hut.requests.items():
                    if old in wanted:
                        wanted[:] = list(dict.fromkeys(new if item == old else item for item in wanted))
