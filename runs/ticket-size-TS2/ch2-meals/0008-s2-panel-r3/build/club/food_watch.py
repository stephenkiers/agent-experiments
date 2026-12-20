"""Keeping an eye on the food for trips still to come, however a change came about.

Run with the other timed work, before and after every request and on every tick, it:

- takes the cook and shopper roles from anyone no longer going, and tells the trip contacts;
- mails each new allergy clash once to the cook and contacts, and again only if it goes and returns;
- once shopping is done, mails the shopper each time there is more to buy.

No mail ever names the person behind an allergy.
"""

from __future__ import annotations

from . import food
from . import notices as tell
from .membership import active_organiser
from .notices import Notice
from .records import ClubRecord, Meal, Trip


def trip_contacts(record: ClubRecord, trip: Trip) -> list[int]:
    """The trip's contacts; if none of them is still an organiser, every organiser."""
    contacts = [member_id for member_id in trip.contacts if active_organiser(record, member_id)]
    if contacts:
        return contacts
    return [member_id for member_id in record.members if active_organiser(record, member_id)]


def tend_food(trip: Trip, places) -> None:
    """`places` is the `TripPlaces` for this moment: its record, settings and notices."""
    _forget_those_not_going(trip, places)
    _tell_of_allergy_clashes(trip, places)
    _tell_of_more_to_buy(trip, places)


def _forget_those_not_going(trip: Trip, places) -> None:
    going = {booking.member_id for booking in trip.going}
    for meal in trip.meals:
        meal.skipping = [member_id for member_id in meal.skipping if member_id in going]
        gone = {member_id for member_id in (meal.cook, meal.shopper)
                if member_id is not None and member_id not in going}
        if not gone:
            continue
        if meal.cook in gone:
            meal.cook = None
        if meal.shopper in gone:
            meal.shopper = None
        everyone = trip_contacts(places.record, trip)
        others = [member_id for member_id in everyone if member_id not in gone]
        if not others:
            others = [member_id for member_id in places.record.members
                      if member_id not in gone and active_organiser(places.record, member_id)]
        _send(places, tell.MEAL_COOK_GONE, others, trip, {"meal_name": meal.name})


def _tell_of_allergy_clashes(trip: Trip, places) -> None:
    for meal in trip.meals:
        eating = food.eaters(places.record, trip, meal, places.settings)
        clashes = food.allergy_counts(meal, eating, places.settings)
        # A clash that has gone is forgotten, so that it is mailed again if it comes back.
        meal.allergy_told = {allergen: told for allergen, told in meal.allergy_told.items() if allergen in clashes}
        for allergen in clashes:
            told = meal.allergy_told.setdefault(allergen, [])
            untold = [member_id for member_id in _to_hear_of_clashes(places.record, trip, meal)
                      if member_id not in told]
            told.extend(untold)
            _send(places, tell.MEAL_ALLERGY, untold, trip, {"meal_name": meal.name, "allergen": allergen})


def _to_hear_of_clashes(record: ClubRecord, trip: Trip, meal: Meal) -> list[int]:
    cook = [meal.cook] if meal.cook is not None else []
    return list(dict.fromkeys(cook + trip_contacts(record, trip)))


def _tell_of_more_to_buy(trip: Trip, places) -> None:
    if trip.bought is None:
        return
    needed = food.amounts_needed(places.record, trip, places.settings)
    short = food.top_ups(needed, trip.bought, places.settings)
    grown = [key for key, line in short.items()
             if key not in trip.top_up_told or line.quantity > trip.top_up_told[key].quantity]
    trip.top_up_told = short        # a smaller top-up is noted without any mail
    if not grown:
        return
    items = "\n".join(f"- {short[key].item}: {food.plain_number(short[key].quantity)} {short[key].unit}"
                      for key in grown)
    _send(places, tell.MEAL_TOP_UP, _to_hear_of_top_ups(places.record, trip, set(grown)), trip, {"items": items})


def _to_hear_of_top_ups(record: ClubRecord, trip: Trip, grown: set) -> list[int]:
    """The shoppers of the meals that need more; failing that any shopper; failing that the contacts."""
    with_shopper = [meal for meal in trip.meals if meal.shopper is not None]
    using = [meal for meal in with_shopper
             if any(food.line_key(ingredient["item"], ingredient["unit"]) in grown
                    for ingredients in (meal.ingredients, *meal.variants.values())
                    for ingredient in ingredients)]
    shoppers = list(dict.fromkeys(meal.shopper for meal in (using or with_shopper)))
    return shoppers or trip_contacts(record, trip)


def _send(places, kind: str, member_ids: list[int], trip: Trip, details: dict) -> None:
    for member_id in member_ids:
        places.notices.append(Notice(kind, member_id, trip.id, dict(details)))
