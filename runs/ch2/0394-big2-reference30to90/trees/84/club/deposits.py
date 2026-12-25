"""Deposits: money paid up front (to a hut, say) and held by one member until the trip is settled.

A trip may have a `deposit_pence` for each person. An organiser records who has paid theirs and who
holds it; the record lives in the trip's ledger (`Ledger.deposits`) and stays when someone stops
going. In the settlement a deposit is money passed on (see budget.py `_work_out`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .deposit_watch import deposit_missing, is_late
from .ledger import Ledger
from .meal_records import read_day
from .money import BadAmount, parse_amount
from .records import Member, Trip
from .refusals import Refusal, bad_request, not_found

if TYPE_CHECKING:  # the office imports this module, so only the type names come from it
    from .office import Caller, ClubOffice


def _amount(value: object, what: str, code: str) -> int:
    try:
        pence = parse_amount(value)
    except BadAmount as problem:
        raise bad_request(str(problem), code)
    if pence < 1:
        raise bad_request(f"The {what} must be more than nothing.", code)
    return pence


def read_deposit(body: dict) -> int | None:
    """Pence for the trip's `deposit`, or None for null."""
    if body.get("deposit") is None:
        return None
    return _amount(body["deposit"], "deposit", "deposit_bad")


def read_deposit_by(body: dict) -> str | None:
    """A real day written YYYY-MM-DD, or None for null."""
    value = body.get("deposit_by")
    if value is None:
        return None
    if isinstance(value, str):
        try:
            return read_day(value)
        except ValueError:
            pass
    raise bad_request("The last day for the deposit must be a real day written like 2027-05-01, or null for none.",
                      "deposit_by_bad")


class DepositDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def _member(self, record, given: object, field: str) -> Member:
        member = None
        if isinstance(given, int) and not isinstance(given, bool):
            member = record.member(given)
        if member is None or not member.active:
            raise bad_request(f"Please give the member number of a member as {field}.", f"{field}_bad")
        return member

    def _refuse_if_settled(self, ledger) -> None:
        if ledger.settled is not None:
            raise Refusal(409, "The accounts for this trip are settled, so its deposits can no longer be "
                               "changed.", "accounts_settled")

    def record(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            ledger = places.record.ledgers.get(trip.id) or Ledger()  # kept only once it has changed
            named = body.get("member_id")
            named = places.record.member(named) if isinstance(named, int) and not isinstance(named, bool) else None
            with self.office._refusal_logged(places, organiser, "recorded a deposit",
                                             member=named if named is not None and named.active else None, trip=trip):
                self._refuse_if_settled(ledger)  # settled is told before the rest of the body is read
            member = self._member(places.record, body.get("member_id"), "member_id")
            holder = self._member(places.record, body.get("held_by"), "held_by")
            if body.get("amount") is not None:
                given = _amount(body["amount"], "amount", "amount_bad")
            else:
                given = None
            booking = trip.booking_of(member.id)
            with self.office._refusal_logged(places, organiser, "recorded a deposit", member=member, trip=trip):
                if booking is None:
                    raise Refusal(409, "Only someone going on the trip, or waiting for a place, can pay a "
                                       "deposit.", "not_booked")
                if given is not None:
                    pence = given
                elif trip.deposit_pence is None:
                    raise Refusal(409, "This trip has no deposit, so please give the amount.", "no_deposit")
                else:
                    pence = trip.deposit_pence * booking.seats
            places.record.ledgers[trip.id] = ledger
            ledger.deposits[member.id] = {"amount_pence": pence, "held_by": holder.id}
            self.office._log(places, organiser, "recorded a deposit", member=member, trip=trip, newer=True)
            return {"amount_pence": pence}

    def remove(self, caller: Caller, trip_id: int, member_id: int) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            ledger = places.record.ledgers.get(trip.id)
            if ledger is not None:
                with self.office._refusal_logged(places, organiser, "took away a deposit",
                                                 member=places.record.member(member_id), trip=trip):
                    self._refuse_if_settled(ledger)
            if ledger is None or member_id not in ledger.deposits:
                raise not_found("deposit")
            del ledger.deposits[member_id]
            self.office._log(places, organiser, "took away a deposit", member=places.record.member(member_id),
                             trip=trip, newer=True)
            return {}

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            ledger = places.record.ledgers.get(trip.id)
            deposits = ledger.deposits if ledger is not None else {}
            if not viewer.organiser:
                if not trip.is_going(viewer.id) and viewer.id not in deposits:
                    raise Refusal(403, "Only an organiser, or someone going or with a deposit, can see "
                                       "deposits.", "not_on_trip")
                return {"due_pence": self._due(trip, viewer.id), "paid_pence": self._paid(deposits, viewer.id),
                        "late": is_late(places, trip, viewer.id), "deposit_by": trip.deposit_by}
            order = [booking.member_id for booking in trip.going]
            order += sorted(member_id for member_id in deposits if member_id not in order)
            people = []
            for member_id in order:
                member = places.record.member(member_id)
                deposit = deposits.get(member_id)
                people.append({
                    "member_id": member_id, "name": member.shown_name if member else "Former member",
                    "due_pence": self._due(trip, member_id), "paid_pence": self._paid(deposits, member_id),
                    "held_by": deposit["held_by"] if deposit else None,
                    "late": is_late(places, trip, member_id)})
            return {"deposits": people}

    @staticmethod
    def _due(trip: Trip, member_id: int) -> int:
        booking = next((b for b in trip.going if b.member_id == member_id), None)
        if booking is None or trip.deposit_pence is None:
            return 0
        return trip.deposit_pence * booking.seats

    @staticmethod
    def _paid(deposits: dict, member_id: int) -> int:
        return deposits[member_id]["amount_pence"] if member_id in deposits else 0


def deposit_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = DepositDesk(office)
    return [
        ("POST", r"/trips/(\d+)/deposits", lambda caller, body, query, trip_id: desk.record(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/deposits", lambda caller, body, query, trip_id: desk.show(caller, trip_id)),
        ("DELETE", r"/trips/(\d+)/deposits/(\d+)",
         lambda caller, body, query, trip_id, member_id: desk.remove(caller, trip_id, member_id)),
    ]
