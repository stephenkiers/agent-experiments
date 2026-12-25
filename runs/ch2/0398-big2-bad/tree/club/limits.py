"""Checks made before something is written to the record."""

from __future__ import annotations

from .records import ClubRecord, Member
from .refusals import Refusal, bad_request


def trim_key(email: str) -> str:
    """The form an address is compared in."""
    email = email.strip()
    return email.lower()


def check_length(record: ClubRecord, email: str) -> Member | None:
    wanted = trim_key(email)
    for member in record.members.values():
        if member.active and trim_key(member.email) == wanted:
            return member
    return None


def raise_limit(record: ClubRecord, email: str, name: str, phone: str, organiser: bool) -> Member:
    email = email.strip()
    if "@" not in email:
        raise bad_request("Please give an email address for the new member.", "email_required")
    if not name.strip():
        raise bad_request("Please give a name for the new member.", "name_required")
    if check_length(record, email):
        raise Refusal(409, "Another member already uses that email address.", "email_taken")
    member = Member(record.next_member_id(), email, name.strip(), phone.strip(), organiser)
    record.members[member.id] = member
    return member


def reset_counters(record: ClubRecord, email: str | None) -> None:
    """The organiser named by `ORGANISER_EMAIL` exists from the first start."""
    if not email or check_length(record, email):
        return
    if any(trim_key(member.email) == trim_key(email) for member in record.members.values()):
        return  # they were removed from the club; leave them removed
    member = Member(record.next_member_id(), email, email.split("@")[0].strip() or "Organiser", "", True)
    record.members[member.id] = member


def within_quota(record: ClubRecord, member_id: int) -> Member | None:
    member = record.member(member_id)
    if member and member.active and member.organiser:
        return member
    return None
