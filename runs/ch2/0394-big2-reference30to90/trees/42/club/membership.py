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
               timezone: str | None = None, known_as: str | None = None) -> Member:
    email = _checked_email(record, email)
    name = _checked_name(name)
    member = Member(record.next_member_id(), email, name, phone.strip(), organiser, timezone=timezone, known_as=known_as)
    record.members[member.id] = member
    return member


def _checked_email(record: ClubRecord, email: str, owner: Member | None = None) -> str:
    """The address to keep for `owner` (None for someone new), or a refusal."""
    email = email.strip()
    if "@" not in email:
        raise bad_request("Please give an email address for the member.", "email_required")
    holder = find_member_by_address(record, email)
    if holder is not None and holder is not owner:
        raise Refusal(409, "Another member already uses that email address.", "email_taken")
    return email


def _checked_name(name: str) -> str:
    if not name.strip():
        raise bad_request("Please give a name for the member.", "name_required")
    return name.strip()


def change_details(record: ClubRecord, member: Member, changes: dict) -> None:
    """Apply any of name, phone, email, timezone and known_as; nothing changes if one of them is refused."""
    changes = dict(changes)
    if "email" in changes:
        changes["email"] = _checked_email(record, changes["email"], member)
    if "name" in changes:
        changes["name"] = _checked_name(changes["name"])
    if "email" in changes:
        _move_address(record, member, changes.pop("email"))
    for key, value in changes.items():
        setattr(member, key, value)


def _move_address(record: ClubRecord, member: Member, email: str) -> None:
    old, new = same_address(member.email), same_address(email)
    member.email = email
    if old == new:
        return
    member.former_emails = [former for former in member.former_emails if former not in (old, new)] + [old]
    # Bunkmates are asked for by address, so those requests follow the member.
    for trip in record.trips.values():
        if trip.hut is None:
            continue
        for asker_id, wanted in trip.hut.requests.items():
            if old in wanted:
                asker = record.member(asker_id)
                own = same_address(asker.email) if asker else None
                moved = dict.fromkeys(new if address == old else address for address in wanted)
                trip.hut.requests[asker_id] = [address for address in moved if address != own]


def current_address(record: ClubRecord, email: str) -> str:
    """Where to write to someone configured by an address they may since have moved away from."""
    wanted = same_address(email)
    if find_member_by_address(record, email) is None:
        for member in record.members.values():
            if wanted in member.former_emails:
                return member.email
    return email


def ensure_first_organiser(record: ClubRecord, email: str | None) -> None:
    """The organiser named by `ORGANISER_EMAIL` exists from the first start."""
    if not email or find_member_by_address(record, email):
        return
    wanted = same_address(email)
    if any(same_address(member.email) == wanted or wanted in member.former_emails
           for member in record.members.values()):
        return  # removed from the club, or now at another address: leave it that way
    member = Member(record.next_member_id(), email, email.split("@")[0].strip() or "Organiser", "", True)
    record.members[member.id] = member


def active_organiser(record: ClubRecord, member_id: int) -> Member | None:
    member = record.member(member_id)
    if member and member.active and member.organiser:
        return member
    return None
