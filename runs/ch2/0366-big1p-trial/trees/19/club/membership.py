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
    _check_email(record, email)
    _check_name(name)
    member = Member(record.next_member_id(), email, name.strip(), phone.strip(), organiser, timezone=timezone)
    record.members[member.id] = member
    return member


def _check_email(record: ClubRecord, email: str, member: Member | None = None) -> None:
    """Refuse an address that will not do; `member` is who it is for, unless they are new."""
    if "@" not in email:
        raise bad_request("Please give an email address for the member.", "email_required")
    if find_member_by_address(record, email) not in (None, member):
        raise Refusal(409, "Another member already uses that email address.", "email_taken")


def _check_name(name: str) -> None:
    if not name.strip():
        raise bad_request("Please give a name for the member.", "name_required")


def correct_member(record: ClubRecord, member: Member, changes: dict) -> bool:
    """Apply `changes` (any of name, phone, email, timezone), all or none.

    True when the address became a different one, not just written differently.
    """
    if "email" in changes:
        _check_email(record, changes["email"].strip(), member)
    if "name" in changes:
        _check_name(changes["name"])
    moved = False
    if "email" in changes:
        old, new = same_address(member.email), same_address(changes["email"])
        moved = old != new
        if moved:
            member.former_emails = [e for e in member.former_emails if e not in (old, new)] + [old]
        member.email = changes["email"].strip()
    if "name" in changes:
        member.name = changes["name"].strip()
    if "phone" in changes:
        member.phone = changes["phone"].strip()
    if "timezone" in changes:
        member.timezone = changes["timezone"]
    return moved


def member_formerly_at(record: ClubRecord, email: str) -> Member | None:
    """Who has this address no longer, if nobody has it now."""
    wanted = same_address(email)
    if any(same_address(member.email) == wanted for member in record.members.values()):
        return None
    return next((m for m in record.members.values() if wanted in m.former_emails), None)


def ensure_first_organiser(record: ClubRecord, email: str | None) -> None:
    """The organiser named by `ORGANISER_EMAIL` exists from the first start."""
    if not email or find_member_by_address(record, email):
        return
    if any(same_address(member.email) == same_address(email) for member in record.members.values()):
        return  # they were removed from the club; leave them removed
    if member_formerly_at(record, email):
        return  # their address has been changed; the old one must not get an account again
    member = Member(record.next_member_id(), email, email.split("@")[0].strip() or "Organiser", "", True)
    record.members[member.id] = member


def active_organiser(record: ClubRecord, member_id: int) -> Member | None:
    member = record.member(member_id)
    if member and member.active and member.organiser:
        return member
    return None
