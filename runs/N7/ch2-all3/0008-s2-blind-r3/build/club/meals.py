"""Meals, diets and shopping for a trip with food.

- Only organisers make, change or remove meals (MD2). From `meal_lock_hours` before the start nobody
  can add, remove or change meals, though an organiser may still name the cook or shopper (M7).
- A meal has main ingredients and optional variants for diets. A person eats the variant for their
  diet, following `diet_fallbacks` (a vegetarian may eat a vegan variant); with no variant at all,
  they eat the main ingredients (M4).
- Eating: a going member can mark themselves out of one meal and their guest follows (M1). Headcount
  is the seats of going bookings, less those out of the meal (MD1, M1).
- An allergy a person has that is in what they eat is flagged. A new flag mails the cook and the trip
  contacts once; it mails again only after the flag goes and returns (M3). Diets are private: only
  the cook and organisers see counts and flags, and only organisers see who has what (M2).
- A cook or shopper who stops going loses the role, and the trip contacts get one mail for it (M9).
- Shopping adds up everyone's food per item and unit, then rounds each line up to its pack step
  (M5, M6). Marking shopping done records what was bought, and that record never shrinks. A later rise
  over what was bought shows as a top-up and mails the shopper once for that rise (M8).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import timedelta

from . import checks
from . import notices as tell
from .membership import active_organiser, find_member_by_address
from .notices import Notice
from .records import ClubRecord, Ingredient, Meal, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settings import ClubSettings

NO_DIET = "none"
UNITS = ("g", "ml", "each")
MAX_PER_PERSON = 1_000_000  # the most of one ingredient anyone is given (a finite, sensible amount)


# ----- diets ------------------------------------------------------------------------------------------


def valid_diets(settings: ClubSettings) -> set[str]:
    fallbacks = settings.diet_fallbacks
    return {NO_DIET} | set(fallbacks) | {target for target in fallbacks.values() if target}


def fallback_chain(diet: str, fallbacks: dict) -> list[str]:
    chain: list[str] = []
    current: str | None = diet
    while current is not None and current not in chain:
        chain.append(current)
        current = fallbacks.get(current)
    return chain


def eaten_from(meal: Meal, diet: str, fallbacks: dict) -> list[Ingredient]:
    """What a person on this diet eats of this meal."""
    for name in fallback_chain(diet, fallbacks):
        if name in meal.variants:
            return meal.variants[name]
    return meal.ingredients


def diet_of(record: ClubRecord, member_id: int) -> dict:
    return record.diets.get(member_id) or {"diet": NO_DIET, "allergies": [], "notes": ""}


@dataclass
class Eater:
    member_id: int
    name: str
    guest: bool
    diet: str
    allergies: list[str]


def eaters(trip: Trip, meal: Meal, record: ClubRecord) -> list[Eater]:
    """Everyone the meal is for: going members and their guests, less those out of this meal.
    A guest eats as the member who brought them, and the member answers for them (B1)."""
    out: list[Eater] = []
    for booking in sorted(trip.going, key=lambda item: item.seq):
        member = record.member(booking.member_id)
        if member is None or booking.member_id in meal.skips:
            continue
        diet = diet_of(record, member.id)
        out.append(Eater(member.id, member.name, False, diet["diet"], list(diet["allergies"])))
        if booking.guest_name:
            out.append(Eater(member.id, booking.guest_name, True, diet["diet"], list(diet["allergies"])))
    return out


def allergy_counts(meal: Meal, people: list[Eater], fallbacks: dict) -> dict[str, int]:
    """For each allergen: how many people who have it are given food that contains it."""
    counts: dict[str, int] = {}
    for person in people:
        present = {allergen for ingredient in eaten_from(meal, person.diet, fallbacks)
                   for allergen in ingredient.allergens}
        for allergen in person.allergies:
            if allergen in present:
                counts[allergen] = counts.get(allergen, 0) + 1
    return counts


def diet_view(record: ClubRecord, member: Member) -> dict:
    diet = diet_of(record, member.id)
    return {"diet": diet["diet"], "allergies": list(diet["allergies"]), "notes": diet["notes"]}


def set_diet(record: ClubRecord, member: Member, body: dict, settings: ClubSettings) -> dict:
    diet = checks.text(body, "diet", "diet")
    known = valid_diets(settings)
    if diet not in known:
        raise bad_request(f"We do not know the diet {diet}. Choose from: {', '.join(sorted(known))}.",
                          "diet_unknown")
    notes = checks.text(body, "notes", "notes", required=False) or ""
    record.diets[member.id] = {"diet": diet, "allergies": checks.words(body, "allergies", "allergies"),
                               "notes": notes}
    return diet_view(record, member)


# ----- the meals themselves --------------------------------------------------------------------------


def create_meal(places, trip: Trip, body: dict) -> Meal:
    _refuse_if_locked(places, trip)
    fields = _meal_fields(body, places.settings, creating=True)
    _refuse_unless_going(trip, fields.get("cook"), fields.get("shopper"))
    meal = Meal(id=trip.next_meal_id(), name=fields["name"], kind=fields["kind"],
                ingredients=fields.get("ingredients", []), variants=fields.get("variants", {}),
                cook=fields.get("cook"), shopper=fields.get("shopper"))
    trip.meals.append(meal)
    return meal


def change_meal(places, trip: Trip, meal_id: int, body: dict) -> Meal:
    meal = _meal(trip, meal_id)
    fields = _meal_fields(body, places.settings, creating=False)
    if any(key not in ("cook", "shopper") for key in fields):
        _refuse_if_locked(places, trip)  # naming a cook or shopper is still allowed near the day (M7)
    _refuse_unless_going(trip, fields.get("cook"), fields.get("shopper"))
    named_before = meal.cook
    for key, value in fields.items():
        setattr(meal, key, value)
    if meal.cook is not None and meal.cook != named_before:
        _tell_new_cook(places, trip, meal)
    return meal


def _tell_new_cook(places, trip: Trip, meal: Meal) -> None:
    """A cook named after an allergy was flagged hears the flags already sent about this meal (M3)."""
    counts = allergy_counts(meal, eaters(trip, meal, places.record), places.settings.diet_fallbacks)
    for allergen in sorted(counts):
        if allergen in meal.allergies_told:
            places.notices.append(Notice(tell.MEAL_ALLERGY, trip_id=trip.id, recipients=[meal.cook],
                                         details={"meal_name": meal.name, "allergen": allergen}))


def remove_meal(places, trip: Trip, meal_id: int) -> None:
    meal = _meal(trip, meal_id)
    _refuse_if_locked(places, trip)
    trip.meals.remove(meal)


def set_eating(trip: Trip, member: Member, meal_id: int, eating: bool) -> dict:
    """Mark a going member in or out of one meal. Repeating it changes nothing (M1)."""
    meal = _meal(trip, meal_id)
    if not trip.is_going(member.id):
        raise Refusal(409, "Only someone going on the trip can mark themselves in or out of a meal.", "not_going")
    if eating and member.id in meal.skips:
        meal.skips.remove(member.id)
    if not eating and member.id not in meal.skips:
        meal.skips.append(member.id)
    return {"eating": eating}


def meal_list(trip: Trip, viewer: Member, record: ClubRecord, settings: ClubSettings) -> list[dict]:
    return [meal_view(trip, meal, viewer, record, settings) for meal in sorted(trip.meals, key=lambda m: m.id)]


def meal_view(trip: Trip, meal: Meal, viewer: Member, record: ClubRecord, settings: ClubSettings) -> dict:
    people = eaters(trip, meal, record)
    view = {
        "id": meal.id, "name": meal.name, "kind": meal.kind,
        "cook": _name(record, meal.cook, viewer), "headcount": len(people),
        "ingredients": [ingredient.to_dict() for ingredient in meal.ingredients],
        "variants": {diet: [ingredient.to_dict() for ingredient in items] for diet, items in meal.variants.items()},
        "eating": trip.is_going(viewer.id) and viewer.id not in meal.skips,
    }
    if viewer.organiser:
        view["cook_id"] = meal.cook
        view["shopper_id"] = meal.shopper
        view["shopper"] = _name(record, meal.shopper, viewer)
    if viewer.organiser or viewer.id == meal.cook:
        diets: dict[str, int] = {}
        for person in people:
            diets[person.diet] = diets.get(person.diet, 0) + 1
        view["diets"] = diets
        counts = allergy_counts(meal, people, settings.diet_fallbacks)
        view["allergy_flags"] = [{"allergen": allergen, "people": counts[allergen]} for allergen in sorted(counts)]
    if viewer.organiser:
        view["people"] = [{"member_id": person.member_id, "name": person.name, "guest": person.guest,
                           "diet": person.diet, "allergies": list(person.allergies)} for person in people]
    return view


def keep_up(places, trip: Trip) -> None:
    """Called at every step of the club's work: cooks who left, allergy conflicts, shopping numbers.

    Only for a trip still open: a past or cancelled trip gets no meal mail (diet changes included)."""
    if not trip.is_open(places.now):
        return
    _cooks_who_left(trip, places.record, places.settings, places.notices)
    _allergy_news(trip, places.record, places.settings, places.notices)
    _shopping_news(trip, places.record, places.settings, places.notices)


# ----- shopping --------------------------------------------------------------------------------------


@dataclass
class _Line:
    key: str
    item: str
    unit: str
    quantity: float
    shoppers: set[int]

    def public(self) -> dict:
        return {"item": self.item, "quantity": self.quantity, "unit": self.unit}


def shopping_lines(trip: Trip, record: ClubRecord, settings: ClubSettings) -> list[_Line]:
    """Everything to buy, as it stands: per item and unit across all meals, rounded up per line."""
    totals: dict[str, dict] = {}
    for meal in trip.meals:
        for person in eaters(trip, meal, record):
            for ingredient in eaten_from(meal, person.diet, settings.diet_fallbacks):
                norm = _item_key(ingredient.item)
                key = f"{norm}|{ingredient.unit}"
                line = totals.setdefault(key, {"item": " ".join(ingredient.item.split()), "norm": norm,
                                               "unit": ingredient.unit, "total": 0.0, "shoppers": set()})
                line["total"] += ingredient.per_person
                if meal.shopper is not None:
                    line["shoppers"].add(meal.shopper)
    steps = {_item_key(name): step for name, step in settings.shopping_steps.items()}
    lines = []
    for key, line in totals.items():
        step = steps.get(line["norm"], steps.get(line["unit"], 1))
        quantity = math.ceil(round(line["total"], 6) / step) * step
        if quantity > 0:
            lines.append(_Line(key, line["item"], line["unit"], _tidy(quantity), line["shoppers"]))
    lines.sort(key=lambda line: (line.item.casefold(), line.unit))
    return lines


def may_shop(member: Member, trip: Trip) -> None:
    """Shopping is for an organiser or a shopper of a meal on this trip."""
    if member.organiser or any(meal.shopper == member.id for meal in trip.meals):
        return
    raise Refusal(403, "Only an organiser or a shopper for this trip can see or mark the shopping.", "not_shopper")


def shopping_view(trip: Trip, record: ClubRecord, settings: ClubSettings) -> dict:
    lines = shopping_lines(trip, record, settings)
    return {
        "items": [line.public() for line in lines],
        "shopped": trip.shopping.done,
        "bought": _bought_lines(trip),
        "top_up": _top_up(trip, lines),
    }


def mark_shopped(trip: Trip, record: ClubRecord, settings: ClubSettings) -> dict:
    lines = shopping_lines(trip, record, settings)
    shopping = trip.shopping
    shopping.done = True
    for line in lines:
        known = shopping.bought.get(line.key, {}).get("quantity", 0)
        shopping.bought[line.key] = {"item": line.item, "unit": line.unit, "quantity": max(known, line.quantity)}
    return {"shopped": True, "bought": _bought_lines(trip), "top_up": _top_up(trip, lines)}


def sheet_text(trip: Trip, record: ClubRecord, settings: ClubSettings, wording) -> str:
    lines = shopping_lines(trip, record, settings)
    lines_text = "\n".join(f"{line.item}: {line.quantity} {line.unit}" for line in lines)
    return wording.write_sheet({"trip_title": trip.title, "going": trip.places_taken(), "lines": lines_text})


def _bought_lines(trip: Trip) -> list[dict]:
    return [dict(line) for _, line in sorted(trip.shopping.bought.items(), key=lambda pair: pair[0])]


def _top_up(trip: Trip, lines: list[_Line]) -> list[dict]:
    if not trip.shopping.done:
        return []
    extra = []
    for line in lines:
        more = line.quantity - trip.shopping.bought.get(line.key, {}).get("quantity", 0)
        if more > 0:
            extra.append({"item": line.item, "quantity": _tidy(more), "unit": line.unit})
    return extra


def _shopping_news(trip: Trip, record: ClubRecord, settings: ClubSettings, notices: list[Notice]) -> None:
    """Mail the shopper once for each rise above what was bought (M8); remember what was seen."""
    lines = shopping_lines(trip, record, settings)
    shopping = trip.shopping
    rises: dict[tuple[int, ...], list[str]] = {}
    for line in lines:
        bought = shopping.bought.get(line.key, {}).get("quantity", 0)
        seen = shopping.seen.get(line.key, 0)
        if shopping.done and line.quantity > bought and line.quantity > seen:
            recipients = tuple(sorted(_shoppers_or_contacts(trip, record, settings, line)))
            rises.setdefault(recipients, []).append(f"{line.item}: {_tidy(line.quantity - bought)} {line.unit}")
    shopping.seen = {line.key: line.quantity for line in lines}
    for recipients, items in rises.items():
        notices.append(Notice(tell.MEAL_TOPUP, trip_id=trip.id, recipients=list(recipients),
                              details={"items": "\n".join(items)}))


def _shoppers_or_contacts(trip: Trip, record: ClubRecord, settings: ClubSettings, line: _Line) -> list[int]:
    """The shoppers of the meals that use this item; the trip contacts if there are none."""
    shoppers = [member_id for member_id in sorted(line.shoppers)
                if record.member(member_id) is not None and record.member(member_id).active]
    return shoppers or _contacts_or_fallback(trip, record, settings)


# ----- the rest of the upkeep -------------------------------------------------------------------------


def _cooks_who_left(trip: Trip, record: ClubRecord, settings: ClubSettings, notices: list[Notice]) -> None:
    going = {booking.member_id for booking in trip.going}
    for meal in trip.meals:
        gone = []
        if meal.cook is not None and meal.cook not in going:
            meal.cook = None
            gone.append("cook")
        if meal.shopper is not None and meal.shopper not in going:
            meal.shopper = None
            gone.append("shopper")
        if gone:
            notices.append(Notice(tell.MEAL_COOK_GONE, trip_id=trip.id,
                                  recipients=_contacts_or_fallback(trip, record, settings),
                                  details={"meal_name": meal.name, "role": " and ".join(gone)}))


def _allergy_news(trip: Trip, record: ClubRecord, settings: ClubSettings, notices: list[Notice]) -> None:
    for meal in trip.meals:
        counts = allergy_counts(meal, eaters(trip, meal, record), settings.diet_fallbacks)
        flagged = sorted(counts)
        fresh = [allergen for allergen in flagged if allergen not in meal.allergies_told]
        meal.allergies_told = flagged
        for allergen in fresh:
            notices.append(Notice(tell.MEAL_ALLERGY, trip_id=trip.id,
                                  recipients=_cook_and_contacts(trip, record, settings, meal),
                                  details={"meal_name": meal.name, "allergen": allergen}))


def _contacts(trip: Trip, record: ClubRecord) -> list[int]:
    return [member_id for member_id in dict.fromkeys(trip.contacts) if active_organiser(record, member_id)]


def _contacts_or_fallback(trip: Trip, record: ClubRecord, settings: ClubSettings) -> list[int]:
    """The trip's contacts; if none of them is still an organiser, the club contact or first organiser (as post.py does)."""
    return _contacts(trip, record) or _fallback_contact(record, settings)


def _fallback_contact(record: ClubRecord, settings: ClubSettings) -> list[int]:
    if settings.club_contact:
        contact = find_member_by_address(record, settings.club_contact)
        if contact is not None and contact.active:
            return [contact.id]
    # the first organiser the club has: the earliest-added organiser still active
    organisers = sorted(member.id for member in record.members.values() if member.active and member.organiser)
    return organisers[:1]


def _cook_and_contacts(trip: Trip, record: ClubRecord, settings: ClubSettings, meal: Meal) -> list[int]:
    ids = ([meal.cook] if meal.cook is not None else []) + _contacts(trip, record)
    if not ids:
        ids = _fallback_contact(record, settings)
    return [member_id for member_id in dict.fromkeys(ids) if record.member(member_id)]


# ----- helpers ---------------------------------------------------------------------------------------


def _meal_fields(body: dict, settings: ClubSettings, creating: bool) -> dict:
    fields: dict = {}
    name = checks.text(body, "name", "meal name", required=creating)
    if name is not None:
        if not name:
            raise bad_request("Please give the meal a name.", "name_required")
        fields["name"] = " ".join(name.split())
    kind = checks.text(body, "kind", "kind of meal", required=creating)
    if kind is not None:
        if kind not in settings.meal_kinds:
            raise bad_request(f"The kind of meal must be one of: {', '.join(settings.meal_kinds)}.", "kind_bad")
        fields["kind"] = kind
    if creating or "ingredients" in body:
        fields["ingredients"] = _ingredients(body.get("ingredients", []))
    if creating or "variants" in body:
        fields["variants"] = _variants(body.get("variants", {}), settings)
    if "cook" in body:
        fields["cook"] = _optional_member(body, "cook")
    if "shopper" in body:
        fields["shopper"] = _optional_member(body, "shopper")
    return fields


def _ingredients(raw: object) -> list[Ingredient]:
    if not isinstance(raw, list):
        raise bad_request("The ingredients must be given as a list.", "ingredients_bad")
    ingredients = []
    for item in raw:
        if not isinstance(item, dict):
            raise bad_request("Each ingredient needs an item, an amount per person and a unit.", "ingredient_bad")
        name = checks.text(item, "item", "ingredient")
        if not name:
            raise bad_request("Please give every ingredient a name.", "item_required")
        amount = item.get("per_person")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount < 0:
            raise bad_request(f"The amount of {name} per person must be a number of zero or more.", "per_person_bad")
        if not math.isfinite(amount) or amount > MAX_PER_PERSON:
            raise bad_request(f"The amount of {name} per person must be a sensible number, up to {MAX_PER_PERSON:g}.",
                              "per_person_bad")
        unit = item.get("unit")
        if unit not in UNITS:
            raise bad_request(f"The unit for {name} must be g, ml or each.", "unit_bad")
        ingredients.append(Ingredient(" ".join(name.split()), amount, unit, checks.words(item, "allergens", "allergens")))
    return ingredients


def _variants(raw: object, settings: ClubSettings) -> dict[str, list[Ingredient]]:
    if not isinstance(raw, dict):
        raise bad_request("The variants must be given as a diet with its ingredients.", "variants_bad")
    known = valid_diets(settings)
    variants = {}
    for diet, items in raw.items():
        if diet not in known:
            raise bad_request(f"We do not know the diet {diet}.", "diet_unknown")
        variants[diet] = _ingredients(items)
    return variants


def _optional_member(body: dict, key: str) -> int | None:
    value = body.get(key)
    if value is None:
        return None
    return checks.member_number(body, key, "person")


def _refuse_unless_going(trip: Trip, cook: int | None, shopper: int | None) -> None:
    for label, member_id in (("cook", cook), ("shopper", shopper)):
        if member_id is not None and not trip.is_going(member_id):
            raise Refusal(409, f"The {label} must be someone going on the trip.", f"{label}_not_going")


def _refuse_if_locked(places, trip: Trip) -> None:
    hours = places.settings.meal_lock_hours
    if places.now >= trip.starts_at - timedelta(hours=hours):
        raise Refusal(409, f"Meals are locked from {hours:g} hours before the trip, so nothing can be added, "
                           "removed or changed now.", "meals_locked")


def _meal(trip: Trip, meal_id: int) -> Meal:
    meal = trip.meal(meal_id)
    if meal is None:
        raise not_found("meal")
    return meal


def _name(record: ClubRecord, member_id: int | None, viewer: Member) -> str | None:
    if member_id is None:
        return None
    member = record.member(member_id)
    if member is None:
        return "Former member"
    return member.name if viewer.organiser else member.short_name


def _item_key(item: str) -> str:
    """Case and spaces in an item are ignored when lines are added up (M5)."""
    return "".join(item.split()).casefold()


def _tidy(value: float) -> int | float:
    rounded = round(value, 3)
    return int(rounded) if float(rounded).is_integer() else rounded
