"""Giving a place to somebody else: one offer per giver, taken by the member it was made to."""

from __future__ import annotations

from . import notices as tell
from .cars import _name_for
from .membership import addresses_for_mail, find_member_by_any_address, same_address
from .notices import Notice
from .places import TripPlaces
from .records import Booking, Member, Trip
from .refusals import Refusal, bad_request


def end_dead_offers(places: TripPlaces) -> None:
    """An offer ends when the giver stops going, the trip is cancelled, or the member has a place."""
    record = places.record
    for trip in record.trips.values():
        if not trip.gives:
            continue
        kept = []
        for gift in trip.gives:
            giver, taker = record.member(gift["from"]), record.member(gift["to"])
            if (trip.cancelled or giver is None or not giver.active or not trip.is_going(gift["from"])
                    or taker is None or not taker.active or taker.forgotten or trip.is_going(gift["to"])):
                continue
            kept.append(gift)
        trip.gives = kept


def offered_to(trip: Trip, member_id: int) -> dict | None:
    """The oldest offer made to this member."""
    return next((g for g in trip.gives if g["to"] == member_id), None)


def offered_by(places: TripPlaces, trip: Trip, viewer: Member) -> str | None:
    if trip.cancelled or trip.has_started(places.now):
        return None
    gift = offered_to(trip, viewer.id)
    giver = places.record.member(gift["from"]) if gift else None
    return _name_for(viewer, giver) if giver else None


def _would_refuse(places: TripPlaces, trip: Trip, member: Member) -> Refusal | None:
    """What would stop the member signing up for the trip, leaving aside a full trip and closed sign-ups."""
    try:
        places._refuse_if_not_yet_open(trip, member)
        places._refuse_if_away(trip, member)
        places._refuse_if_clash(trip, member.id)
        places._refuse_if_too_few_walks(trip, member, False)
        if places.settings.emergency_required and not member.emergency:
            raise Refusal(409, "Please give an emergency contact before you sign up for a trip.",
                          "emergency_required")
    except Refusal as refusal:
        return refusal
    return None


def give(places: TripPlaces, trip: Trip, giver: Member, body: dict) -> bool:
    """Offer the giver's place to the member with the address; True when anything changed."""
    if "to" not in body or not (body["to"] is None or isinstance(body["to"], str)):
        raise bad_request("Say who the place is for: an email address, or null to take the offer back.", "to_bad")
    address = body["to"]
    if address is not None and same_address(address) in {same_address(a) for a in addresses_for_mail(giver)}:
        raise bad_request("That is your own address.", "to_yourself")
    if not trip.is_going(giver.id):
        raise Refusal(409, "You are not going on this trip, so you have no place to give.", "not_going")
    if trip.cancelled or trip.has_started(places.now):
        raise Refusal(409, "This trip is cancelled or has started, so a place cannot be given.", "trip_closed")
    end_dead_offers(places)
    mine = next((g for g in trip.gives if g["from"] == giver.id), None)
    if address is None:
        if mine is None:
            return False
        trip.gives.remove(mine)
        return True
    found = find_member_by_any_address(places.record, address.strip()) if address.strip() else None
    taker = found[0] if found else None
    if (taker is None or taker.forgotten or trip.is_going(taker.id) or taker.id == giver.id
            or _would_refuse(places, trip, taker) is not None):
        return False
    if mine is not None and mine["to"] == taker.id:
        return False
    if mine is not None:
        trip.gives.remove(mine)
    trip.gives.append({"from": giver.id, "to": taker.id})
    places.notices.append(Notice(tell.PLACE_GIVEN, taker.id, trip.id, {"giver": _name_for(taker, giver)}))
    return True


def take(places: TripPlaces, trip: Trip, member: Member) -> dict:
    places._refuse_if_cancelled(trip)
    if trip.has_started(places.now):
        raise Refusal(409, "This trip has already started, so the place can no longer be taken.", "trip_started")
    end_dead_offers(places)
    gift = offered_to(trip, member.id)
    if gift is None:
        raise Refusal(409, "No place is on offer to you for this trip.", "no_gift")
    refusal = _would_refuse(places, trip, member)
    if refusal is not None:
        raise refusal
    giver = places.record.member(gift["from"])
    old = trip.booking_of(giver.id)
    booking = trip.booking_of(member.id)
    if booking is not None:
        trip.waiting.remove(booking)
        booking.drop_guest()
    else:
        booking = Booking(member.id)
    trip.going[trip.going.index(old)] = booking
    trip.gives = [g for g in trip.gives if g["from"] != giver.id and g["to"] != member.id]
    offer = trip.offer
    if offer and offer.holder == member.id:
        offer.holder = None
        offer.expires_at = None
    places.notices.append(Notice(tell.PLACE_TAKEN_OVER, giver.id, trip.id,
                                 {"taker": _name_for(giver, member)}))
    places.fill_free_places(trip)
    return {"status": "going"}
