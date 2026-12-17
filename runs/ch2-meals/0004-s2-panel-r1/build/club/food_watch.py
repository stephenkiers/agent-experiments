"""What food changes someone must hear about, worked out from the records after every change.

Because it looks at how things stand, it does not matter what caused a change: a drop-out, a new
allergy, an edited meal. It only looks at trips that are still to come and not cancelled.
"""

from __future__ import annotations

from . import catering
from . import notices as tell
from .notices import Notice
from .places import TripPlaces
from .records import Trip


def watch_food(places: TripPlaces, trip: Trip) -> None:
    if not trip.meals:
        return
    _clear_leavers(places, trip)
    _flag_new_clashes(places, trip)
    _ask_for_top_up(places, trip)


def _clear_leavers(places: TripPlaces, trip: Trip) -> None:
    """Someone no longer going gives up their food jobs and their opt-outs."""
    going = {booking.member_id for booking in trip.going}
    for meal in trip.meals:
        meal.skipping = [member_id for member_id in meal.skipping if member_id in going]
        leavers = {member_id for member_id in (meal.cook, meal.shopper) if member_id and member_id not in going}
        if not leavers:
            continue
        jobs = [job for job, holder in (("cooking", meal.cook), ("shopping", meal.shopper)) if holder in leavers]
        meal.cook = None if meal.cook in leavers else meal.cook
        meal.shopper = None if meal.shopper in leavers else meal.shopper
        places.notices.append(Notice(tell.MEAL_COOK_GONE, trip_id=trip.id, to_contacts=True,
                                     not_to=sorted(leavers),
                                     details={"meal_name": meal.name, "jobs": " and ".join(jobs)}))


def _flag_new_clashes(places: TripPlaces, trip: Trip) -> None:
    """Each clash is mailed once; it is mailed again only if it goes away and comes back.

    A cook given the meal after the clash began is told too, once.
    """
    for meal in trip.meals:
        at_table = catering.eaters(places.record, trip, meal)
        cooks = [meal.cook] if meal.cook else []
        alerted = {}
        for flag in catering.allergy_flags(meal, at_table, places.settings):
            allergen = flag["allergen"]
            told = meal.alerted.get(allergen)
            new_clash = told is None
            new_cooks = [cook for cook in cooks if new_clash or cook not in told]
            if new_clash or new_cooks:
                places.notices.append(Notice(tell.MEAL_ALLERGY, trip_id=trip.id, to_contacts=new_clash,
                                             to_members=new_cooks,
                                             details={"meal_name": meal.name, "allergen": allergen}))
            alerted[allergen] = (told or []) + new_cooks
        meal.alerted = alerted


def _ask_for_top_up(places: TripPlaces, trip: Trip) -> None:
    """Once the shopping is done, each rise beyond what was bought is mailed once."""
    if trip.bought is None:
        return
    need = catering.shopping_need(places.record, trip, places.settings)
    now_needed = {key: line["quantity"] for key, line in need.items()}
    rose = any(quantity > trip.last_need.get(key, 0) and quantity > trip.bought.get(key, {}).get("quantity", 0)
               for key, quantity in now_needed.items())
    trip.last_need = now_needed
    if not rose:
        return
    shoppers = sorted({meal.shopper for meal in trip.meals if meal.shopper})
    items = "\n".join(f"- {line['item']}: {line['quantity']} {line['unit']}"
                      for line in catering.top_up(need, trip.bought))
    places.notices.append(Notice(tell.MEAL_TOPUP, trip_id=trip.id, to_members=shoppers,
                                 to_contacts=not shoppers, details={"items": items}))
