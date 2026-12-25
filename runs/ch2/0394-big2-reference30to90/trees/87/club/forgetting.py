"""Forgetting somebody who has left: what the club holds about them goes, the accounts still add up.

`refusal_for` says whether it may be done yet; `forget` does it. A member who was merged into another
is forgotten by the addresses kept in `ClubRecord.merged_away`, since nothing else is left of them.
"""

from __future__ import annotations

import re

from .access import AccessRecord
from .budget import TripBudget
from .membership import same_address
from .records import FORMER_MEMBER, ClubRecord, Member
from .refusals import Refusal

FORMER_ADDRESS = "former member"  # in the logs, where the address of the one forgotten was
GUEST = "Guest"


def refusal_for(record: ClubRecord, budget: TripBudget, member_id: int | None, addresses: list[str],
                organiser_email: str | None) -> Refusal | None:
    """Why they cannot be forgotten yet, or None."""
    if organiser_email and same_address(organiser_email) in {same_address(a) for a in addresses}:
        return Refusal(409, "That address is the one the club's first organiser uses, so it cannot be forgotten.",
                       "forget_organiser")
    if member_id is None:
        return None
    for trip in record.trips.values():
        if trip.has_started(budget.places.now) and any(item.out(member_id) for item in trip.kit):
            return Refusal(409, "They still have kit out, so they cannot be forgotten yet.", "forget_kit")
    for ledger in record.ledgers.values():
        settled = ledger.settled
        if settled is not None and any(member_id in (p["from"], p["to"]) and not p.get("paid")
                                       for p in settled["payments"]):
            return Refusal(409, "They still have a payment to make or to receive that is not marked paid, "
                                "so they cannot be forgotten yet.", "forget_unpaid")
    for trip_id, ledger in record.ledgers.items():
        trip = record.trips.get(trip_id)
        if ledger.settled is not None or trip is None:
            continue
        holds = any(deposit["held_by"] == member_id for deposit in ledger.deposits.values())
        if holds or member_id in ledger.deposits or _in_the_costs(budget, trip, ledger, member_id):
            return Refusal(409, "They share or paid a cost, or have paid or hold a deposit, on a trip whose "
                                "accounts are not settled, so they cannot be forgotten yet.", "forget_accounts")
    return None


def _in_the_costs(budget: TripBudget, trip, ledger, member_id: int) -> bool:
    if not ledger.costs:
        return False
    figures = budget._work_out(trip, ledger)
    return any(share["member_id"] == member_id for share in figures["shares"])


def forget(record: ClubRecord, access: AccessRecord, member_id: int, addresses: list[str]) -> None:
    """Take away all they were. There is no member for one who was merged into another."""
    member = record.member(member_id)
    wanted = {same_address(a) for a in addresses if a.strip()}
    names = _names_of(member)
    if member is not None:
        member.name = FORMER_MEMBER
        member.email = ""
        member.second_email = None
        member.phone = ""
        member.timezone = None
        member.known_as = None
        member.emergency = None
        member.away = []
        member.former_emails = []
        member.forgotten = True
        record.diets.pop(member.id, None)
    if member is None:
        record.merged_away[member_id] = []  # still known to have been, so that forgetting twice is no news

    for trip in record.trips.values():
        every = trip.every_booking()
        for booking in every:
            if booking.member_id == member_id:
                booking.answers = {}
                if booking.guest_name:
                    booking.guest_name, booking.guest_diet, booking.guest_allergies = GUEST, "none", []
        for item in trip.feedback:
            if item.member_id == member_id:
                item.comment = ""
        if trip.hut is not None:
            trip.hut.requests.pop(member_id, None)
            for asker_id, asked in list(trip.hut.requests.items()):
                trip.hut.requests[asker_id] = [a for a in asked if same_address(a) not in wanted]

    for entry in record.log:
        _former_address(entry, ("by", "member"), wanted)
        if isinstance(entry.get("refused"), str):
            entry["refused"] = _unnamed(entry["refused"], wanted, names)
    for item in record.deleted_trips:
        if item["deleted_by"] in names:
            item["deleted_by"] = FORMER_MEMBER
    for ledger in record.ledgers.values():
        for entry in ledger.log:
            _former_address(entry, ("by",), wanted)
        if ledger.settled is not None:
            _scrub_settled(ledger.settled, member_id)

    _scrub_failures(record, wanted, names)
    record.mailbox[:] = [mail for mail in record.mailbox if mail["member_id"] != member_id]
    for mail in record.mailbox:  # what is kept for others does not name them
        for key in ("subject", "body"):
            mail[key] = _unnamed(mail[key], wanted, names)
        mail["reply_to"] = [a for a in mail.get("reply_to", []) if same_address(str(a)) not in wanted]
    access.sessions = {k: v for k, v in access.sessions.items() if v.get("member_id") != member_id}
    access.links = {k: v for k, v in access.links.items() if v.get("member_id") != member_id}
    access.link_requests = {k: v for k, v in access.link_requests.items() if same_address(k) not in wanted}


def _names_of(member: Member | None) -> list[str]:
    if member is None:
        return []
    found = {member.name.strip(), member.shown_name.strip(), member.short_name.strip(),
             (member.known_as or "").strip()}
    return sorted((name for name in found if len(name) >= 2), key=len, reverse=True)


def _former_address(entry: dict, keys: tuple[str, ...], wanted: set[str]) -> None:
    for key in keys:
        value = entry.get(key)
        if isinstance(value, str) and same_address(value) in wanted:
            entry[key] = FORMER_ADDRESS


def _scrub_settled(settled: dict, member_id: int) -> None:
    for share in settled.get("shares", []):
        if share.get("member_id") == member_id and "name" in share:
            share["name"] = FORMER_MEMBER
    for payment in settled.get("payments", []):
        if payment.get("from") == member_id and "from_name" in payment:
            payment["from_name"] = FORMER_MEMBER
        if payment.get("to") == member_id and "to_name" in payment:
            payment["to_name"] = FORMER_MEMBER


def _scrub_failures(record: ClubRecord, wanted: set[str], names: list[str]) -> None:
    """Mail to them that could not be sent goes; in what could not be sent to others they are not named."""
    kept = []
    for failure in record.mail_failures:
        message = failure.get("message")
        if isinstance(message, dict) and same_address(str(message.get("to", ""))) in wanted:
            continue
        failure = dict(failure)
        failure["error"] = _unnamed(str(failure.get("error", "")), wanted, names)
        if isinstance(message, dict):
            message = dict(message)
            for key in ("subject", "body"):
                if isinstance(message.get(key), str):
                    message[key] = _unnamed(message[key], wanted, names)
            if isinstance(message.get("reply_to"), list):
                message["reply_to"] = [a for a in message["reply_to"] if same_address(str(a)) not in wanted]
            failure["message"] = message
        kept.append(failure)
    record.mail_failures[:] = kept


def _unnamed(text: str, wanted: set[str], names: list[str]) -> str:
    for address in sorted(wanted, key=len, reverse=True):
        text = re.sub(re.escape(address), FORMER_ADDRESS, text, flags=re.IGNORECASE)
    for name in names:
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", FORMER_MEMBER, text)
    return text
