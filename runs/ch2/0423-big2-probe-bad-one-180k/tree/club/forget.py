"""Forget somebody who has left: what they gave us goes, the accounts still add up."""

from __future__ import annotations

from .limits import trim_key
from .records import FORMER, Member, new_guest
from .refusals import Refusal, not_found
from .settling import people_sharing


def routes(office):
    return [("POST", r"/members/(\d+)/forget", lambda caller, body, query, member_id: forget(office, caller, int(member_id)))]


def forget(office, caller, member_id: int) -> dict:
    with office._work() as book:
        organiser = office._organiser(book, caller)
        record = office.record
        member = record.member(member_id)
        if member is None:
            raise not_found("member")
        office._intend(book, organiser, "forgot a member", member=member)
        if member.forgotten:
            return {}
        if member.active:
            raise Refusal(409, "This person is still a member, so they cannot be forgotten.", "still_member")
        addresses = {trim_key(a) for a in [member.email, *member.former_emails, member.second_email or ""] if a.strip()}
        seed = office.server.organiser_email
        if seed and trim_key(seed) in addresses:
            raise Refusal(409, "That address is the club's own organiser address, so it cannot be forgotten.",
                          "organiser_address")
        _check_kit(office, member_id, book.now)
        _check_accounts(office, member_id)
        office._did(book, organiser, "forgot a member", member=member)
        _scrub(office, member, addresses)
        return {}


def _check_kit(office, member_id: int, now) -> None:
    for trip in office.record.trips.values():
        for key in trip.kit_taken.get(member_id, {}):
            if trip.kit_out(member_id, key, now):
                raise Refusal(409, "They still have kit out from a trip, so they cannot be forgotten yet.", "kit_out")


def _check_accounts(office, member_id: int) -> None:
    record = office.record
    for ledger in record.ledgers.values():
        if ledger.settled is None:
            continue
        for line in ledger.settled.get("payments", []):
            if member_id in (line["from"], line["to"]) and not line.get("paid", False):
                raise Refusal(409, "They still have a payment to make or to receive, so they cannot be forgotten yet.",
                              "payment_open")
    for trip in record.trips.values():
        ledger = record.ledgers.get(trip.id)
        if ledger is not None and ledger.settled is not None:
            continue
        if any(member_id == payer or member_id == held["held_by"] for payer, held in trip.deposits.items()):
            raise Refusal(409, "They have a deposit on a trip whose accounts are not settled yet.", "accounts_open")
        if ledger is None:
            continue
        usual = None
        for cost in ledger.costs:
            if cost.paid_by == member_id:
                shares = True
            elif cost.split:
                shares = any(part["member_id"] == member_id for part in cost.split)
            elif cost.shared_by:
                shares = member_id in cost.shared_by
            else:
                if usual is None:
                    usual = member_id in people_sharing(trip, ledger, office.settings)
                shares = usual
            if shares:
                raise Refusal(409, "They share or paid a cost on a trip whose accounts are not settled yet.",
                              "accounts_open")


def _scrub(office, member: Member, addresses: set[str]) -> None:
    record = office.record
    names = {n for n in (member.entered_name, member.name, member.short_name) if n and n != FORMER}
    texts = names | {a for a in [member.email, *member.former_emails, member.second_email or ""] if a.strip()}
    if member.phone.strip():
        texts.add(member.phone.strip())
    member.entered_name, member.known_as, member.email = FORMER, None, ""
    member.former_emails, member.phone, member.timezone, member.emergency = [], "", None, None
    member.forgotten = True
    member.second_email = None
    member.away = []
    record.diets.pop(member.id, None)

    def gone(address) -> bool:
        return isinstance(address, str) and trim_key(address) in addresses

    for entry in record.log:
        for key in ("by", "member"):
            if gone(entry.get(key)):
                entry[key] = "former member"
    for ledger in record.ledgers.values():
        for entry in ledger.log:
            if gone(entry.get("by")):
                entry["by"] = "former member"
    for trip in record.trips.values():
        trip.answers.pop(member.id, None)
        for one in trip.feedback:
            if one["member_id"] == member.id:
                one["comment"] = ""
        for booking in trip.going + trip.waiting:
            if booking.member_id == member.id:
                many = len(booking.guests) > 1
                booking.guests = [new_guest("Guest %d" % (n + 1) if many else "Guest") for n in range(len(booking.guests))]
        hut = trip.hut
        if hut is not None:
            hut.requests.pop(member.id, None)
            for asked, emails in hut.requests.items():
                hut.requests[asked] = [e for e in emails if not gone(e)]
    record.mailbox[:] = [one for one in record.mailbox if one["member_id"] != member.id]
    record.mail_failures[:] = [one for one in record.mail_failures if not gone(one.get("message", {}).get("to"))]
    for one in record.mail_failures:
        one["message"] = _wipe(one.get("message"), texts)
    for table in (office.access.sessions, office.access.links):
        for token in [t for t, item in table.items() if item.get("member_id") == member.id]:
            del table[token]
    for key in [k for k in office.access.link_requests if gone(k)]:
        del office.access.link_requests[key]


def _wipe(value, texts: set[str]):
    """What mail that could not be sent says about them, in the mail to other people."""
    if isinstance(value, str):
        for text in sorted(texts, key=len, reverse=True):
            value = value.replace(text, FORMER)
        return value
    if isinstance(value, list):
        return [_wipe(item, texts) for item in value]
    if isinstance(value, dict):
        return {key: _wipe(item, texts) for key, item in value.items()}
    return value
