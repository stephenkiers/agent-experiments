"""Meals on a trip: what is cooked, who eats it, what to buy, and which allergies a meal breaks.

- Who eats: each member going who has not stepped out of the meal, and each guest of such a member.
  A guest eats on the diet and with the allergies of the member who brought them: the host answers
  for them.
- A diet picks the variant of a dish it may eat: its own variant, else its fallback in
  `diet_fallbacks`, else the main ingredients. Diets are data: the club adds one in its settings.
- An allergy is a hard flag. A preference (vegetarian) never flags. A new conflict mails the cook
  and the trip's contacts once; it is mailed again only after it has gone and come back.
- Shopping: each line is added up over every meal, then rounded up once per unit (`shopping_steps`).
  Once shopping is marked done, more people going means a top-up for the shopper.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from . import checks
from . import notices as tell
from .notices import Notice
from .records import ClubRecord, Ingredient, Member, Meal, Trip
from .refusals import bad_request
from .settings import ClubSettings

UNITS = ("g", "ml", "each")


@dataclass
class Eater:
    member_id: int           # for a guest, the member who brought them
    diet: str
    allergies: list[str]
    guest: bool


@dataclass
class ShoppingLine:
    key: str                 # "item|unit": one line for one item in one unit
    item: str
    unit: str
    total: float = 0.0       # added up before rounding
    meal_ids: set[int] = field(default_factory=set)


# ----- rules ----------------------------------------------------------------------------------------

def meal_locked(trip: Trip, settings: ClubSettings, now: datetime) -> bool:
    """From `meal_lock_hours` before the start, the meals themselves are fixed."""
    return now >= trip.starts_at - timedelta(hours=settings.meal_lock_hours)


def eaters_of(trip: Trip, record: ClubRecord, meal: Meal) -> list[Eater]:
    eaters: list[Eater] = []
    for booking in trip.going:
        if booking.member_id in meal.skips:
            continue
        diet = record.diet_of(booking.member_id)
        eaters.append(Eater(booking.member_id, diet.diet, diet.allergies, guest=False))
        if booking.guest_name:
            eaters.append(Eater(booking.member_id, diet.diet, diet.allergies, guest=True))
    return eaters


def ingredients_for(meal: Meal, diet: str, fallbacks: dict[str, str | None]) -> list[Ingredient]:
    """The ingredients a diet eats: its own variant, else the fallback's, else the main ones."""
    current: str | None = diet
    seen: set[str] = set()
    while current is not None and current not in seen:
        seen.add(current)
        if current in meal.variants:
            return meal.variants[current]
        current = fallbacks.get(current)
    return meal.ingredients


def allergy_flags(trip: Trip, record: ClubRecord, settings: ClubSettings, meal: Meal) -> dict[str, int]:
    """Each allergen that a meal breaks for someone eating it, with how many people it reaches."""
    counts: dict[str, int] = {}
    for eater in eaters_of(trip, record, meal):
        ingredients = ingredients_for(meal, eater.diet, settings.diet_fallbacks)
        hit = {word for ingredient in ingredients for word in ingredient.allergens if word in eater.allergies}
        for word in hit:
            counts[word] = counts.get(word, 0) + 1
    return counts


def shopping_lines(trip: Trip, record: ClubRecord, settings: ClubSettings) -> dict[str, ShoppingLine]:
    lines: dict[str, ShoppingLine] = {}
    for meal in trip.meals:
        for eater in eaters_of(trip, record, meal):
            for ingredient in ingredients_for(meal, eater.diet, settings.diet_fallbacks):
                item = _tidy(ingredient.item).lower()
                key = f"{item}|{ingredient.unit}"
                line = lines.setdefault(key, ShoppingLine(key, item, ingredient.unit))
                line.total += float(ingredient.per_person)
                line.meal_ids.add(meal.id)
    return {key: line for key, line in lines.items() if line.total > 0}


def quantity(line: ShoppingLine, settings: ClubSettings) -> float:
    """The amount to buy: the line added up, rounded up once to the pack size for its unit."""
    step = settings.shopping_steps.get(line.unit, 1)
    value = math.ceil(round(line.total / step, 9)) * step
    return int(value) if float(value).is_integer() else round(value, 2)


def going_count(trip: Trip) -> int:
    return sum(booking.seats for booking in trip.going)


def contact_ids(trip: Trip, record: ClubRecord) -> list[int]:
    """The trip's contacts who are still organisers of the club."""
    found = []
    for member_id in trip.contacts:
        member = record.member(member_id)
        if member and member.active and member.organiser:
            found.append(member_id)
    return found


def check_meals(trip: Trip, record: ClubRecord, settings: ClubSettings, notices: list[Notice]) -> None:
    """Called as the club works: announces new allergy conflicts and shopping top-ups."""
    contacts = contact_ids(trip, record)
    for meal in trip.meals:
        current = sorted(allergy_flags(trip, record, settings, meal))
        new = [word for word in current if word not in meal.flagged]
        meal.flagged = current
        if meal.cook is None:
            meal.cook_told = None
        # A cook named after the conflicts exist is told all of them, once.
        cook_is_new = meal.cook is not None and meal.cook != meal.cook_told and bool(current)
        if cook_is_new:
            notices.append(Notice(tell.MEAL_ALLERGY, meal.cook, trip.id,
                                  {"meal_name": meal.name, "allergen": ", ".join(current)}))
            meal.cook_told = meal.cook
        if new:
            recipients = set(contacts) | ({meal.cook} if meal.cook is not None else set())
            if cook_is_new:
                recipients.discard(meal.cook)  # already told every conflict above
            if not recipients:
                # Nobody to name: the mail goes to the club's reply address instead (see post).
                recipients = {None}
            for member_id in sorted(recipients, key=lambda member: (member is None, member or 0)):
                notices.append(Notice(tell.MEAL_ALLERGY, member_id, trip.id,
                                      {"meal_name": meal.name, "allergen": ", ".join(new)}))
    _check_shopping(trip, record, settings, notices, contacts)


def _check_shopping(trip: Trip, record: ClubRecord, settings: ClubSettings, notices: list[Notice],
                    contacts: list[int]) -> None:
    if not trip.shopped:
        return
    lines = shopping_lines(trip, record, settings)
    current = {key: quantity(line, settings) for key, line in lines.items()}
    increases: dict[str, tuple[ShoppingLine, float]] = {}
    for key, amount in current.items():
        bought = trip.bought.get(key, 0)
        if amount > trip.seen_quantities.get(key, bought) and amount > bought:
            increases[key] = (lines[key], amount - bought)
    trip.seen_quantities = current  # a drop clears the top-up without any mail
    if not increases:
        return
    per_member: dict[int, list[str]] = {}
    for line, extra in increases.values():
        shoppers = {meal.shopper for meal in trip.meals
                    if meal.id in line.meal_ids and meal.shopper is not None}
        for member_id in shoppers or set(contacts):
            per_member.setdefault(member_id, []).append(f"{line.item}: {_number(extra)} {line.unit}")
    for member_id in sorted(per_member):
        notices.append(Notice(tell.MEAL_TOPUP, member_id, trip.id,
                              {"items": "\n".join(sorted(per_member[member_id])),
                               "going": str(going_count(trip))}))


def mark_shopped(trip: Trip, lines: dict[str, ShoppingLine], settings: ClubSettings,
                 only_meals: set[int] | None = None) -> dict[str, ShoppingLine]:
    """Record the quantities as bought. A drop in headcount never shrinks the record.

    With `only_meals` (a shopper's own meals), only lines made entirely of those meals are recorded;
    a line shared with someone else's meal is left for an organiser. Returns the lines recorded."""
    everything = {key: quantity(line, settings) for key, line in lines.items()}
    if only_meals is not None:
        lines = {key: line for key, line in lines.items() if line.meal_ids and line.meal_ids <= only_meals}
    for key in lines:
        trip.bought[key] = max(trip.bought.get(key, 0), everything[key])
    trip.seen_quantities = everything  # every line is accounted for, so only later increases are news
    trip.shopped = True
    return lines


def top_up(trip: Trip, lines: dict[str, ShoppingLine], settings: ClubSettings) -> list[dict]:
    """What still has to be bought, beyond what was recorded as bought."""
    found = []
    for key, line in lines.items():
        amount = quantity(line, settings)
        bought = trip.bought.get(key, 0)
        if trip.shopped and amount > bought:
            found.append({"item": line.item, "quantity": _number(amount - bought), "unit": line.unit})
    return found


def shopping_items(lines: dict[str, ShoppingLine], settings: ClubSettings) -> list[dict]:
    return [{"item": line.item, "quantity": quantity(line, settings), "unit": line.unit}
            for line in sorted(lines.values(), key=lambda line: (line.item, line.unit))]


def print_fields(trip: Trip, lines: dict[str, ShoppingLine], settings: ClubSettings) -> dict:
    """The shopping sheet: no names and no diets."""
    rows = [f"{item['item']}: {_number(item['quantity'])} {item['unit']}" for item in shopping_items(lines, settings)]
    return {"trip_title": trip.title, "going": str(going_count(trip)), "lines": "\n".join(rows)}


# ----- cooks and shoppers ---------------------------------------------------------------------------

def let_go(trip: Trip, member_id: int, record: ClubRecord, notices: list[Notice]) -> None:
    """Someone stops going: they lose any cook or shopper role, and the contacts are told once per meal."""
    contacts = contact_ids(trip, record)
    for meal in trip.meals:
        if member_id in meal.skips:
            meal.skips.remove(member_id)  # stepping out belongs to one trip-going, not to the next
        roles = []
        if meal.cook == member_id:
            roles.append("cook")
            meal.cook = None
        if meal.shopper == member_id:
            roles.append("shopper")
            meal.shopper = None
        if roles:
            for contact in contacts:
                if contact != member_id:
                    notices.append(Notice(tell.MEAL_COOK_GONE, contact, trip.id,
                                          {"meal_name": meal.name, "role": " and ".join(roles)}))


# ----- reading what people send ---------------------------------------------------------------------

def read_meal(body: dict, settings: ClubSettings, partial: bool) -> dict:
    """The meal's own fields from a request. With `partial`, only the fields sent are read."""
    values: dict = {}
    if not partial or "name" in body:
        name = checks.text(body, "name", "meal name") or ""
        if not name:
            raise bad_request("Please give the meal a name.", "name_required")
        values["name"] = name
    if not partial or "kind" in body:
        kind = checks.text(body, "kind", "kind of meal") or ""
        if kind not in settings.meal_kinds:
            raise bad_request(f"The kind of meal must be one of: {', '.join(settings.meal_kinds)}.", "kind_bad")
        values["kind"] = kind
    if not partial or "ingredients" in body:
        values["ingredients"] = _read_ingredients(body.get("ingredients", []), "ingredients")
    if "variants" in body or not partial:
        raw = body.get("variants", {})
        if not isinstance(raw, dict):
            raise bad_request("The variants must be given by diet, each with a list of ingredients.", "variants_bad")
        variants = {}
        for diet, items in raw.items():
            if diet not in settings.known_diets():
                raise bad_request(f"We do not know the diet {diet}.", "diet_unknown")
            variants[diet] = _read_ingredients(items, f"{diet} variant")
        values["variants"] = variants
    return values


def read_role(body: dict, key: str) -> int | None:
    """A cook or shopper given as a member number, or null to clear the role."""
    value = body.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise bad_request(f"The {key} must be given by member number.", f"{key}_bad")
    return value


def read_diet(body: dict, settings: ClubSettings) -> dict:
    diet = checks.text(body, "diet", "diet") or ""
    if diet not in settings.known_diets():
        raise bad_request(f"We do not know the diet {diet}. Use none, vegetarian or vegan.", "diet_unknown")
    notes = checks.text(body, "notes", "notes", required=False) or ""
    return {"diet": diet, "allergies": _words(body.get("allergies"), "allergies"), "notes": notes}


def _read_ingredients(raw: object, label: str) -> list[Ingredient]:
    if not isinstance(raw, list):
        raise bad_request(f"The {label} must be a list.", "ingredients_bad")
    return [_read_ingredient(item) for item in raw]


def _read_ingredient(item: object) -> Ingredient:
    if not isinstance(item, dict):
        raise bad_request("Each ingredient needs an item, an amount per person and a unit.", "ingredient_bad")
    name = checks.text(item, "item", "ingredient") or ""
    if not name:
        raise bad_request("Please give each ingredient a name.", "item_required")
    per_person = item.get("per_person")
    if isinstance(per_person, bool) or not isinstance(per_person, (int, float)) or per_person < 0:
        raise bad_request(f"The amount per person of {name} must be a number of zero or more.", "per_person_bad")
    if item.get("unit") not in UNITS:
        raise bad_request("The unit must be g, ml or each.", "unit_bad")
    return Ingredient(_tidy(name), per_person, item["unit"], _words(item.get("allergens"), "allergens"))


def _words(raw: object, label: str) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, list) or any(not isinstance(word, str) for word in raw):
        raise bad_request(f"The {label} must be a list of words.", f"{label}_bad")
    words: list[str] = []
    for word in raw:
        word = word.strip().lower()
        if word and word not in words:
            words.append(word)
    return words


def _tidy(text: str) -> str:
    return " ".join(text.split())


def _number(value: float) -> int | float:
    return int(value) if float(value).is_integer() else round(value, 2)


# ----- what people are shown ------------------------------------------------------------------------

def meal_view(trip: Trip, record: ClubRecord, settings: ClubSettings, meal: Meal, viewer: Member) -> dict:
    """Plain members see the dish, who cooks it and how many eat it. Diets are seen by the cook and
    organisers as counts; only organisers see who has what. Notes never appear."""
    eaters = eaters_of(trip, record, meal)
    view = {
        "id": meal.id, "name": meal.name, "kind": meal.kind,
        "ingredients": [ingredient.to_dict() for ingredient in meal.ingredients],
        "variants": {diet: [ingredient.to_dict() for ingredient in items]
                     for diet, items in meal.variants.items()},
        "cook": meal.cook, "shopper": meal.shopper, "headcount": len(eaters),
        "eating": trip.is_going(viewer.id) and viewer.id not in meal.skips,
    }
    if viewer.organiser or viewer.id == meal.cook:
        counts: dict[str, int] = {}
        for eater in eaters:
            counts[eater.diet] = counts.get(eater.diet, 0) + 1
        view["diets"] = counts
        flags = allergy_flags(trip, record, settings, meal)
        view["allergy_flags"] = [{"allergen": word, "people": flags[word]} for word in sorted(flags)]
    if viewer.organiser:
        view["people"] = [{"member_id": eater.member_id, "name": record.member(eater.member_id).name
                           if record.member(eater.member_id) else "Former member",
                           "diet": eater.diet, "allergies": list(eater.allergies), "guest": eater.guest}
                          for eater in eaters]
    return view
