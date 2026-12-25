"""Forgetting somebody who has left: what is personal goes for good, the accounts stay as they were.

Names read `Former member` afterwards, and their addresses read `former member` in the logs.
"""

from __future__ import annotations

from . import kit_back
from . import poll_book as polls
from .membership import same_address
from .records import FORMER_MEMBER, ClubRecord, Guest, Member
from .refusals import Refusal

LOG_NAME = "former member"


def addresses_of(member: Member) -> list[str]:
    return [a for a in [member.email, member.second_email or "", *member.former_emails] if a.strip()]


def refuse_if_needed(record: ClubRecord, member: Member, organiser_email: str | None, budget, now=None) -> None:
    mine = {same_address(a) for a in addresses_of(member)}
    if organiser_email and same_address(organiser_email) in mine:
        raise Refusal(409, "That address is the organiser address of the club, so it cannot be forgotten.",
                      "organiser_address")
    for trip in (record.trips.values() if now is not None else ()):
        if any(row[0] == member.id for row in kit_back.rows(trip, now)):
            raise Refusal(409, "They still have kit out from a trip, so they cannot be forgotten yet.", "kit_out")
    for trip_id, ledger in record.ledgers.items():
        if ledger.settled is not None:
            for payment in ledger.settled["payments"]:
                if member.id in (payment["from"], payment["to"]) and not payment.get("paid", False):
                    raise Refusal(409, "They still have a payment to make or to receive that is not marked "
                                       "paid, so they cannot be forgotten yet.", "payment_open")
            continue
        trip = record.trips.get(trip_id)
        if trip is not None and _in_open_accounts(budget, trip, ledger, member.id):
            raise Refusal(409, "They share or paid a cost, or paid or hold a deposit, on a trip whose "
                               "accounts are not settled, so they cannot be forgotten yet.", "accounts_open")


def _in_open_accounts(budget, trip, ledger, member_id: int) -> bool:
    if member_id in ledger.deposits or any(d["held_by"] == member_id for d in ledger.deposits.values()):
        return True
    for cost in ledger.costs:
        if cost.paid_by == member_id:
            return True
        if cost.split is not None and any(part["member_id"] == member_id for part in cost.split):
            return True
        if cost.shared_by is not None and member_id in cost.shared_by:
            return True
    if any(drop["member_id"] == member_id for drop in ledger.late_drops):
        return True
    if not ledger.costs:
        return False
    figures = budget._work_out(trip, ledger)
    return any(s["member_id"] == member_id and (s["owes_pence"] or s["paid_pence"]) for s in figures["shares"])


def forget(record: ClubRecord, access, member: Member) -> None:
    mine = {same_address(a) for a in addresses_of(member)}
    for entry in record.log:
        for key in ("by", "member"):
            if entry.get(key) and same_address(entry[key]) in mine:
                entry[key] = LOG_NAME
    for ledger in record.ledgers.values():
        _scrub_ledger(ledger, member.id, mine)
    record.mail_failures = [f for f in record.mail_failures
                            if same_address(str(f.get("message", {}).get("to", ""))) not in mine]
    record.diets.pop(member.id, None)
    polls.forget_member(record, member.id)
    record.mailbox = [m for m in record.mailbox if m["member_id"] != member.id]
    for trip in record.trips.values():
        trip.answers.pop(member.id, None)
        for entry in trip.feedback:
            if entry["member_id"] == member.id:
                entry["comment"] = ""
        booking = trip.booking_of(member.id)
        if booking is not None and booking.guest_name:
            booking.guests = [Guest(f"Guest {n}" if len(booking.guests) > 1 else "Guest")
                              for n, _ in enumerate(booking.guests, 1)]
        if trip.hut:
            for emails in trip.hut.requests.values():
                emails[:] = [e for e in emails if same_address(e) not in mine]
    for table in (access.links, access.sessions):
        for token in [t for t, entry in table.items() if entry.get("member_id") == member.id]:
            del table[token]
    for key in [k for k in access.link_requests if same_address(k) in mine]:
        del access.link_requests[key]
    member.entered_name = FORMER_MEMBER
    member.known_as = None
    member.email = ""
    member.second_email = None
    member.away = []
    member.former_emails = []
    member.phone = ""
    member.timezone = None
    member.emergency = None
    member.forgotten = True


def _scrub_ledger(ledger, member_id: int, mine: set[str]) -> None:
    for entry in ledger.log:
        if entry.get("by") and same_address(entry["by"]) in mine:
            entry["by"] = LOG_NAME
    if ledger.settled is None:
        return
    for share in ledger.settled["shares"]:
        if share["member_id"] == member_id:
            share["name"] = FORMER_MEMBER
    for payment in ledger.settled["payments"]:
        for side in ("from", "to"):
            if payment[side] == member_id and f"{side}_name" in payment:
                payment[f"{side}_name"] = FORMER_MEMBER
