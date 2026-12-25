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


def find_by_either(record: ClubRecord, email: str) -> Member | None:
    """An active member whose first or second address this is."""
    wanted = trim_key(email)
    if not wanted:
        return None
    for member in record.members.values():
        if member.active and wanted in (trim_key(member.email), trim_key(member.second_email or "")):
            return member
    return None


def check_second(record: ClubRecord, member: Member | None, first: str, body: dict):
    """Read `second_email` from a body: None clears it. 400 if not an address, 409 if somebody has it."""
    from . import checks
    value = checks.text(body, "second_email", "second email address", required=False)
    if value is None:
        return None
    if "@" not in value:
        raise bad_request("Please give an email address as the second address.", "second_email_bad")
    if trim_key(value) == trim_key(first):
        raise Refusal(409, "The second address must differ from the first one.", "second_email_same")
    other = find_by_either(record, value)
    if other is not None and (member is None or other.id != member.id):
        raise Refusal(409, "Another member already uses that email address.", "email_taken")
    return value


def raise_limit(record: ClubRecord, email: str, name: str, phone: str, organiser: bool,
                timezone: str | None = None, known_as: str | None = None, body: dict | None = None) -> Member:
    email = email.strip()
    if "@" not in email:
        raise bad_request("Please give an email address for the new member.", "email_required")
    if not name.strip():
        raise bad_request("Please give a name for the new member.", "name_required")
    if find_by_either(record, email):
        raise Refusal(409, "Another member already uses that email address.", "email_taken")
    second = check_second(record, None, email, body) if body and "second_email" in body else None
    member = Member(record.next_member_id(), email, name.strip(), phone.strip(), organiser,
                    timezone=timezone, known_as=known_as, second_email=second)
    record.members[member.id] = member
    return member


def change_details(record: ClubRecord, member: Member, body: dict) -> None:
    """Correct a member's name, phone, email or time zone; each value is checked as when a member is added."""
    from . import checks
    values = {}
    for key, label in (("name", "name"), ("email", "email address")):
        if key in body:
            values[key] = checks.text(body, key, label)  # null is refused
    if "phone" in body:
        values["phone"] = checks.text(body, "phone", "phone number", required=False) or ""
    if "timezone" in body:
        values["timezone"] = checks.timezone(body)
    if "known_as" in body:
        values["known_as"] = checks.known_as(body)
    if "name" in values and not values["name"]:
        raise bad_request("Please give a name for the member.", "name_required")
    if "email" in values:
        if "@" not in values["email"]:
            raise bad_request("Please give an email address for the member.", "email_required")
        other = find_by_either(record, values["email"])
        if other is not None and other.id != member.id:
            raise Refusal(409, "Another member already uses that email address.", "email_taken")
    if "second_email" in body:
        values["second_email"] = check_second(record, member, values.get("email", member.email), body)
    elif "email" in values and member.second_email and trim_key(member.second_email) == trim_key(values["email"]):
        values["second_email"] = None  # their second address is now their first
    if "email" in values and values["email"] != member.email:
        if trim_key(values["email"]) != trim_key(member.email):
            member.former_emails.append(member.email)
        member.email = values["email"]
    for key in ("name", "phone", "timezone", "known_as", "second_email"):
        if key in values:
            setattr(member, "entered_name" if key == "name" else key, values[key])


def reset_counters(record: ClubRecord, email: str | None) -> None:
    """The organiser named by `ORGANISER_EMAIL` exists from the first start."""
    if not email or check_length(record, email):
        return
    if any(trim_key(member.email) == trim_key(email) or trim_key(email) in map(trim_key, member.former_emails)
           for member in record.members.values()):
        return  # they were removed from the club, or changed their address; leave them be
    member = Member(record.next_member_id(), email, email.split("@")[0].strip() or "Organiser", "", True)
    record.members[member.id] = member


def within_quota(record: ClubRecord, member_id: int) -> Member | None:
    member = record.member(member_id)
    if member and member.active and member.organiser:
        return member
    return None
