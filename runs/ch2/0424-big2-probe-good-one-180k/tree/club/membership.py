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


def find_member_by_any_address(record: ClubRecord, email: str) -> tuple[Member, bool] | None:
    """The member with this first or second address, and whether it is their second one."""
    wanted = same_address(email)
    for member in record.members.values():
        if member.active and member.email and same_address(member.email) == wanted:
            return member, False
    for member in record.members.values():
        if member.active and member.second_email and same_address(member.second_email) == wanted:
            return member, True
    return None


def refuse_address_if_taken(record: ClubRecord, email: str, member_id: int | None, *, second: bool = False) -> None:
    """409 when another member has the address, as their first or second; a second one may not be the member's own first."""
    found = find_member_by_any_address(record, email)
    if found is not None and found[0].id != member_id:
        raise Refusal(409, "Another member already uses that email address.", "email_taken")
    own = record.members.get(member_id) if member_id is not None else None
    if second and own is not None and same_address(own.email) == same_address(email):
        raise Refusal(409, "That is already the member's first email address.", "second_email_same")


def addresses_for_mail(member: Member) -> list[str]:
    """Where a mail to the member goes: the first address, and the second when there is one."""
    found = [member.email]
    if member.second_email and same_address(member.second_email) != same_address(member.email):
        found.append(member.second_email)
    return found


def add_member(record: ClubRecord, email: str, name: str, phone: str, organiser: bool) -> Member:
    email = email.strip()
    if "@" not in email:
        raise bad_request("Please give an email address for the new member.", "email_required")
    if not name.strip():
        raise bad_request("Please give a name for the new member.", "name_required")
    refuse_address_if_taken(record, email, None)
    member = Member(record.next_member_id(), email, name.strip(), phone.strip(), organiser)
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
