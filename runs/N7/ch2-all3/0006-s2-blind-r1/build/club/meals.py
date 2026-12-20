"""Meals and shopping: what is cooked, who eats it, what to buy, and who is told what.

A member's diet and allergies belong to the member (`PUT /diet`), not to a trip. A meal has main
ingredients and, for some diets, its own variant. A person eats the variant for their diet, or the
variant of the diet they may fall back to (`diet_fallbacks`), or else the main ingredients. A guest
eats what their host eats.

`arrange` runs after every change to a trip: it clears a cook or shopper who is no longer going, mails
the trip's contacts about allergy conflicts and roles that have gone, and mails the shopper about
top-ups (only when the amount to buy goes up).
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta

from . import checks
from . import notices as tell
from .notices import Notice
from .plans import Ingredient, Meal
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settings import UNITS, ClubSettings

MAIN = "main"


# ----- who is told: the trip's contacts ---------------------------------------------------------

def contact_emails(record: ClubRecord, trip: Trip, settings: ClubSettings) -> list[str]:
    """The trip's contacts who are still organisers. If there are none, the club contact or, failing that,
    the first organiser, as the post does for replies, so that a warning is never sent to nobody."""
    emails: list[str] = []
    for member_id in trip.contacts:
        member = record.member(member_id)
        if member is not None and member.active and member.organiser and member.email not in emails:
            emails.append(member.email)
    if emails:
        return emails
    if settings.club_contact:
        return [settings.club_contact]
    organisers = sorted((m for m in record.members.values() if m.active and m.organiser), key=lambda m: m.id)
    return [organisers[0].email] if organisers else []


# ----- diets and what each person eats --------------------------------------------------------

def resolve(meal: Meal, diet: str, fallbacks: dict) -> tuple[str, list[Ingredient]]:
    """The variant this diet eats: its own, else its fallback's, and so on; else the main ingredients."""
    seen: set[str] = set()
    current: str | None = diet
    while current is not None and current not in seen:
        seen.add(current)
        if current in meal.variants:
            return current, meal.variants[current]
        current = fallbacks.get(current)
    return MAIN, meal.ingredients


def eaters(trip: Trip, meal: Meal, record: ClubRecord, settings: ClubSettings):
    """Each person going who is eating this meal: (booking, diet, allergies, variant key, ingredients)."""
    for booking in trip.going:
        if booking.member_id in meal.skips:
            continue
        entry = record.diet_of(booking.member_id)
        key, ingredients = resolve(meal, entry["diet"], settings.diet_fallbacks)
        yield booking, entry["diet"], set(entry["allergies"]), key, ingredients


def flags_for(trip: Trip, meal: Meal, record: ClubRecord, settings: ClubSettings) -> dict[str, int]:
    """Allergens that someone eating this meal has, with the number of people (seats) it affects."""
    flags: dict[str, int] = {}
    for booking, _diet, allergies, _key, ingredients in eaters(trip, meal, record, settings):
        if not allergies:
            continue
        hit = {allergen for ingredient in ingredients for allergen in ingredient.allergens} & allergies
        for allergen in hit:
            flags[allergen] = flags.get(allergen, 0) + booking.seats
    return flags


def headcount(trip: Trip, meal: Meal, record: ClubRecord, settings: ClubSettings) -> int:
    return sum(booking.seats for booking, *_ in eaters(trip, meal, record, settings))


# ----- shopping -----------------------------------------------------------------------------

def _line_key(item: str, unit: str) -> str:
    """Case and spaces in the item do not matter; different units are different lines."""
    return f"{''.join(item.lower().split())}|{unit}"


def _round_up(total: float, step: float | None) -> float:
    if not step:
        quantity = total
    else:
        quantity = math.ceil(total / step - 1e-9) * step
    if isinstance(quantity, float) and quantity.is_integer():
        return int(quantity)
    return quantity


def shopping_lines(trip: Trip, record: ClubRecord, settings: ClubSettings) -> dict[str, dict]:
    """What to buy for the whole trip: each item added up over the meals, then rounded up to a pack."""
    totals: dict[str, dict] = {}
    for meal in trip.meals:
        groups: dict[str, list] = {}
        for booking, _diet, _allergies, key, ingredients in eaters(trip, meal, record, settings):
            groups.setdefault(key, [0, ingredients])[0] += booking.seats
        for count, ingredients in groups.values():
            for ingredient in ingredients:
                if ingredient.per_person <= 0:
                    continue
                key = _line_key(ingredient.item, ingredient.unit)
                total = totals.setdefault(key, {"item": ingredient.item.strip(), "unit": ingredient.unit,
                                                "total": 0})
                total["total"] += ingredient.per_person * count
    lines = {}
    for key, total in totals.items():
        if total["total"] <= 0:
            continue
        lines[key] = {"item": total["item"], "unit": total["unit"],
                      "quantity": _round_up(total["total"], settings.shopping_steps.get(total["unit"]))}
    return lines


def top_ups(trip: Trip, lines: dict[str, dict]) -> dict[str, dict]:
    """What is needed beyond what was recorded as bought. A headcount drop never shrinks the record."""
    result = {}
    for key, line in lines.items():
        extra = line["quantity"] - trip.shopping.bought.get(key, {}).get("quantity", 0)
        if extra > 0:
            result[key] = {"item": line["item"], "unit": line["unit"], "quantity": extra}
    return result


def finish_shopping(trip: Trip, lines: dict[str, dict]) -> None:
    """Record what was bought: for each item, at least what was already recorded. A headcount drop never
    shrinks the record, so the items already bought stay bought."""
    bought: dict[str, dict] = {}
    for key in set(lines) | set(trip.shopping.bought):
        now = lines.get(key, {})
        before = trip.shopping.bought.get(key, {})
        entry = dict(now) if now else dict(before)
        entry["quantity"] = max(now.get("quantity", 0), before.get("quantity", 0))
        bought[key] = entry
    trip.shopping.shopped = True
    trip.shopping.bought = bought
    trip.shopping.mailed = {}


def _as_text(entries) -> list[str]:
    return [f"{entry['item']}: {entry['quantity']} {entry['unit']}"
            for entry in sorted(entries, key=lambda entry: entry["item"].lower())]


def shopping_view(trip: Trip, lines: dict[str, dict]) -> dict:
    extras = top_ups(trip, lines) if trip.shopping.shopped else {}
    return {
        "items": [{"item": line["item"], "quantity": line["quantity"], "unit": line["unit"]}
                  for line in sorted(lines.values(), key=lambda line: line["item"].lower())],
        "shopped": trip.shopping.shopped,
        "top_up": [{"item": entry["item"], "quantity": entry["quantity"], "unit": entry["unit"]}
                   for entry in sorted(extras.values(), key=lambda entry: entry["item"].lower())],
    }


def done_view(trip: Trip) -> dict:
    return {"shopped": True,
            "bought": [{"item": line["item"], "quantity": line["quantity"], "unit": line["unit"]}
                       for line in sorted(trip.shopping.bought.values(), key=lambda line: line["item"].lower())],
            "top_up": []}


def sheet_text(trip: Trip, lines: dict[str, dict], wording) -> str:
    body = "\n".join(_as_text(lines.values()))
    _subject, text = wording.write("sheet", {"trip_title": trip.title, "going": trip.places_taken(),
                                             "lines": body})
    return text


def require_shopper(trip: Trip, member: Member) -> None:
    if member.organiser or any(meal.shopper == member.id for meal in trip.meals):
        return
    raise Refusal(403, "Only an organiser or a shopper for this trip can see the shopping.", "not_shopper")


# ----- the rules, run after every change --------------------------------------------------------

def arrange(trip: Trip, record: ClubRecord, settings: ClubSettings, notices: list[Notice]) -> None:
    going = {booking.member_id for booking in trip.going}
    contacts = contact_emails(record, trip, settings)

    for meal in trip.meals:
        gone = []
        if meal.cook is not None and meal.cook not in going:
            gone.append("cook")
            meal.cook = None
        if meal.shopper is not None and meal.shopper not in going:
            gone.append("shopper")
            meal.shopper = None
        for address in (contacts if gone else []):
            notices.append(Notice(kind=tell.MEAL_COOK_GONE, trip_id=trip.id, address=address,
                                  details={"meal_name": meal.name, "role": " and ".join(gone)}))

    for meal in trip.meals:
        flags = flags_for(trip, meal, record, settings)
        new = sorted(allergen for allergen in flags if allergen not in meal.flagged)
        meal.flagged = sorted(flags)
        cook = record.member(meal.cook) if meal.cook is not None else None
        cook_id = cook.id if cook is not None else None
        if new:
            recipients = list(contacts)
            if cook is not None and cook.email not in recipients:
                recipients.insert(0, cook.email)
            for allergen in new:
                for address in recipients:
                    notices.append(Notice(kind=tell.MEAL_ALLERGY, trip_id=trip.id, address=address,
                                          details={"meal_name": meal.name, "allergen": allergen}))
        elif cook is not None and flags and cook_id != meal.warned_cook:
            # a cook named after the conflict was raised is warned now, with every current conflict
            for allergen in sorted(flags):
                notices.append(Notice(kind=tell.MEAL_ALLERGY, trip_id=trip.id, address=cook.email,
                                      details={"meal_name": meal.name, "allergen": allergen}))
        meal.warned_cook = cook_id if flags else None

    if trip.shopping.shopped:
        lines = shopping_lines(trip, record, settings)
        extras = top_ups(trip, lines)
        mailed = trip.shopping.mailed
        increased = []
        for key in set(extras) | set(mailed):
            extra = extras[key]["quantity"] if key in extras else 0
            if extra > mailed.get(key, 0) and key in extras:
                increased.append(extras[key])
            if extra > 0:
                mailed[key] = extra
            else:
                mailed.pop(key, None)
        if increased:
            items = "\n".join(_as_text(increased))
            shoppers = sorted({meal.shopper for meal in trip.meals if meal.shopper is not None})
            for member_id in shoppers:
                notices.append(Notice(kind=tell.MEAL_TOPUP, member_id=member_id, trip_id=trip.id,
                                      details={"items": items}))
            if not shoppers:
                for address in contacts:
                    notices.append(Notice(kind=tell.MEAL_TOPUP, trip_id=trip.id, address=address,
                                          details={"items": items}))


# ----- the organiser's and members' calls ---------------------------------------------------------

def locked(trip: Trip, settings: ClubSettings, now: datetime) -> bool:
    return now >= trip.starts_at - timedelta(hours=settings.meal_lock_hours)


def refuse_if_locked(trip: Trip, settings: ClubSettings, now: datetime) -> None:
    if locked(trip, settings, now):
        raise Refusal(409, "The meals for this trip are now fixed, so they cannot be changed.", "meals_locked")


def find(trip: Trip, meal_id: int) -> Meal:
    meal = next((meal for meal in trip.meals if meal.id == meal_id), None)
    if meal is None:
        raise not_found("meal")
    return meal


def _ingredient(raw: object) -> Ingredient:
    if not isinstance(raw, dict):
        raise bad_request("Each ingredient must be given with an item, an amount and a unit.", "ingredient_bad")
    item = raw.get("item")
    if not isinstance(item, str) or not item.strip():
        raise bad_request("Each ingredient needs an item name.", "item_required")
    per_person = raw.get("per_person")
    if (isinstance(per_person, bool) or not isinstance(per_person, (int, float))
            or not math.isfinite(per_person) or per_person < 0):
        raise bad_request(f"The amount per person of {item.strip()} must be a number of zero or more.",
                          "per_person_bad")
    unit = raw.get("unit")
    if unit not in UNITS:
        raise bad_request(f"The unit for {item.strip()} must be g, ml or each.", "unit_bad")
    allergens = raw.get("allergens", [])
    if not isinstance(allergens, list) or any(not isinstance(word, str) for word in allergens):
        raise bad_request(f"The allergens for {item.strip()} must be a list of words.", "allergens_bad")
    words = list(dict.fromkeys(word.strip().lower() for word in allergens if word.strip()))
    return Ingredient(item.strip(), per_person, unit, words)


def _ingredients(raw: object) -> list[Ingredient]:
    if not isinstance(raw, list):
        raise bad_request("The ingredients must be given as a list.", "ingredients_bad")
    return [_ingredient(item) for item in raw]


def read_meal(body: dict, settings: ClubSettings, partial: bool) -> dict:
    """The meal fields given in the body, checked. A partial read takes only what is present."""
    fields: dict = {}
    if not partial or "name" in body:
        name = checks.text(body, "name", "meal name")
        if not name:
            raise bad_request("Please give the meal a name.", "name_required")
        fields["name"] = name
    if not partial or "kind" in body:
        kind = checks.text(body, "kind", "kind of meal")
        if kind not in settings.meal_kinds:
            raise bad_request(f"The kind of meal must be one of: {', '.join(settings.meal_kinds)}.", "kind_bad")
        fields["kind"] = kind
    if not partial or "ingredients" in body:
        fields["ingredients"] = _ingredients(body.get("ingredients", []))
    if not partial or "variants" in body:
        raw = body.get("variants", {})
        if not isinstance(raw, dict):
            raise bad_request("The variants must be given by diet, each with its list of ingredients.",
                              "variants_bad")
        allowed = settings.diets - {"none"}
        for diet in raw:
            if diet not in allowed:
                raise bad_request(f"There is no diet called {diet}. Diets are: {', '.join(sorted(allowed))}.",
                                  "variant_diet_unknown")
        fields["variants"] = {diet: _ingredients(items) for diet, items in raw.items()}
    return fields


def read_roles(body: dict) -> dict:
    roles = {}
    for key in ("cook", "shopper"):
        if key in body:
            value = body[key]
            if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
                raise bad_request(f"The {key} must be given by their member number.", f"{key}_bad")
            roles[key] = value
    return roles


def check_roles(trip: Trip, roles: dict) -> None:
    for key, member_id in roles.items():
        if member_id is not None and not trip.is_going(member_id):
            raise Refusal(409, f"The {key} must be someone going on the trip.", f"{key}_not_going")


def new_meal(trip: Trip, fields: dict, roles: dict) -> Meal:
    trip.meal_seq += 1
    meal = Meal(id=trip.meal_seq, name=fields["name"], kind=fields["kind"],
                ingredients=fields.get("ingredients", []), variants=fields.get("variants", {}),
                cook=roles.get("cook"), shopper=roles.get("shopper"))
    trip.meals.append(meal)
    return meal


def update_meal(meal: Meal, fields: dict, roles: dict) -> None:
    for key, value in fields.items():
        setattr(meal, key, value)
    for key, value in roles.items():
        setattr(meal, key, value)


def set_eating(trip: Trip, meal: Meal, member: Member, eating: bool) -> None:
    """Mark yourself out of one meal, or back in. A guest follows the host. Repeats do nothing."""
    if not trip.is_going(member.id):
        raise Refusal(409, "Only someone going on the trip can mark themselves out of a meal.", "not_going")
    if eating:
        meal.skips = [member_id for member_id in meal.skips if member_id != member.id]
    elif member.id not in meal.skips:
        meal.skips.append(member.id)


def read_diet(body: dict, settings: ClubSettings) -> dict:
    diet = checks.text(body, "diet", "diet")
    if diet not in settings.diets:
        raise bad_request(f"The diet must be one of: {', '.join(sorted(settings.diets))}.", "diet_bad")
    raw = body.get("allergies", [])
    if not isinstance(raw, list) or any(not isinstance(word, str) for word in raw):
        raise bad_request("The allergies must be given as a list of words.", "allergies_bad")
    allergies = list(dict.fromkeys(word.strip().lower() for word in raw if word.strip()))
    notes = checks.text(body, "notes", "notes", required=False) or ""
    return {"diet": diet, "allergies": allergies, "notes": notes}


def _name(record: ClubRecord, member_id: int | None, full: bool) -> str | None:
    member = record.member(member_id) if member_id is not None else None
    if member is None:
        return None
    return member.name if full else member.short_name


def meal_view(trip: Trip, meal: Meal, viewer: Member, record: ClubRecord, settings: ClubSettings) -> dict:
    organiser = viewer.organiser
    cook_view = organiser or meal.cook == viewer.id
    view = {
        "id": meal.id, "name": meal.name, "kind": meal.kind,
        "ingredients": [item.to_dict() for item in meal.ingredients],
        "headcount": headcount(trip, meal, record, settings),
        "cook": meal.cook, "cook_name": _name(record, meal.cook, organiser),
        "eating": trip.is_going(viewer.id) and viewer.id not in meal.skips,
    }
    if cook_view:
        diets: dict[str, int] = {}
        for booking, diet, _allergies, _key, _ingredients in eaters(trip, meal, record, settings):
            diets[diet] = diets.get(diet, 0) + booking.seats
        view["diets"] = diets
        view["allergy_flags"] = [{"allergen": allergen, "people": people}
                                 for allergen, people in sorted(flags_for(trip, meal, record, settings).items())]
        view["variants"] = {diet: [item.to_dict() for item in items] for diet, items in meal.variants.items()}
    if organiser:
        view["shopper"] = meal.shopper
        view["shopper_name"] = _name(record, meal.shopper, True)
        view["people"] = []
        for booking in sorted(trip.going, key=lambda item: item.order):
            entry = record.diet_of(booking.member_id)
            member = record.member(booking.member_id)
            view["people"].append({"member_id": booking.member_id,
                                   "name": member.name if member else "Former member",
                                   "diet": entry["diet"], "allergies": list(entry["allergies"]),
                                   "eating": booking.member_id not in meal.skips})
    return view
