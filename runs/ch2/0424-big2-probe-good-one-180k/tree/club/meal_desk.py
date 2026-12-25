"""The meal planner's door: the calls for meals, diets, skips and shopping.

It borrows the club office's one lock and its way of knowing who is asking, so a meal change
is saved, logged and followed by the due work in the same way as any other change. The rules
themselves are in `meal_rules`, the reading of requests in `meal_input`.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone

from . import checks
from .clock import club_time_text, member_zone, write_time
from . import meal_input as read
from . import meal_rules as rules
from . import meal_words as words
from .meal_records import Diet, Meal, Shopped, TripMeals
from .office import Caller, ClubOffice
from .notices import Notice
from .places import TripPlaces
from .records import Member, Trip
from .refusals import Refusal, bad_request, not_found, organisers_only

PLAN_KEYS = ("name", "kind", "ingredients", "variants", "date")
ROLE_KEYS = ("cook", "shopper")


class MealDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def routes(self) -> list[tuple[str, str, object]]:
        return [
            ("PUT", r"/diet", lambda caller, body, query: self.set_diet(caller, body)),
            ("GET", r"/diet", lambda caller, body, query: self.show_diet(caller)),
            ("POST", r"/trips/(\d+)/meals", lambda caller, body, query, trip_id: (201, self.add_meal(caller, trip_id, body))),
            ("GET", r"/trips/(\d+)/meals", lambda caller, body, query, trip_id: self.list_meals(caller, trip_id, query)),
            ("PATCH", r"/trips/(\d+)/meals/(\d+)", lambda caller, body, query, trip_id, meal_id: self.change_meal(caller, trip_id, meal_id, body)),
            ("DELETE", r"/trips/(\d+)/meals/(\d+)", lambda caller, body, query, trip_id, meal_id: self.remove_meal(caller, trip_id, meal_id)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/volunteer", lambda caller, body, query, trip_id, meal_id: self.volunteer(caller, trip_id, meal_id, body)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/brief", lambda caller, body, query, trip_id, meal_id: self.brief(caller, trip_id, meal_id)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/attendance", lambda caller, body, query, trip_id, meal_id: self.set_attendance(caller, trip_id, meal_id, body)),
            ("POST", r"/trips/(\d+)/menu", lambda caller, body, query, trip_id: self.send_menu(caller, trip_id, body)),
            ("GET", r"/trips/(\d+)/menu", lambda caller, body, query, trip_id: self.show_menu(caller, trip_id)),
            ("GET", r"/trips/(\d+)/shopping", lambda caller, body, query, trip_id: self.shopping(caller, trip_id)),
            ("POST", r"/trips/(\d+)/shopping/done", lambda caller, body, query, trip_id: self.shopping_done(caller, trip_id, body)),
            ("GET", r"/trips/(\d+)/shopping/print", lambda caller, body, query, trip_id: self.print_sheet(caller, trip_id)),
        ]

    # ----- diets ---------------------------------------------------------------------------

    def set_diet(self, caller: Caller, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            current = places.record.diets.get(member.id) or Diet()
            diet = current.diet
            if "diet" in body:
                diet = (checks.text(body, "diet", "diet") or "").lower()
                if diet not in self.office.settings.meals.known_diets():
                    raise bad_request("That diet is not one the club plans meals for.")
            allergies = read.words(body["allergies"], "allergies") if "allergies" in body else current.allergies
            notes = (checks.text(body, "notes", "notes", required=False) if "notes" in body else current.notes) or ""
            places.record.diets[member.id] = Diet(diet, allergies, notes)
            return {}

    def show_diet(self, caller: Caller) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            return (places.record.diets.get(member.id) or Diet()).to_dict()

    # ----- the plan --------------------------------------------------------------

    def add_meal(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            self._plan_may_change(trip, places)
            settings = self.office.settings.meals
            meal_id = self._plan(places, trip).next_id
            meal = Meal(meal_id, checks.text(body, "name", "meal name") or "", read.kind(body, settings),
                        read.ingredients(body.get("ingredients", []), settings),
                        read.variants(body.get("variants", {}), settings))
            if not meal.name:
                raise bad_request("Please give the meal a name.")
            self._set_roles(places, trip, meal, body)
            if body.get("date") is not None:
                meal.date = checks.calendar_date(body["date"])
            plan = self._plan(places, trip)
            plan.meals.append(meal)
            plan.next_id += 1
            self.office._log(places, organiser, "added a meal to the meal plan", trip=trip)
            return {"id": meal.id}

    def change_meal(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            if any(key in body for key in PLAN_KEYS) or not any(key in body for key in ROLE_KEYS):
                self._plan_may_change(trip, places)  # who cooks and shops may still change after the lock
            elif trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            settings = self.office.settings.meals
            if "name" in body:
                meal.name = checks.text(body, "name", "meal name") or meal.name
            if "kind" in body:
                meal.kind = read.kind(body, settings)
            if "ingredients" in body:
                meal.ingredients = read.ingredients(body["ingredients"], settings)
            if "variants" in body:
                meal.variants = read.variants(body["variants"], settings)
            if "date" in body:
                before = meal.date
                meal.date = None if body["date"] is None else checks.calendar_date(body["date"])
                if before is not None and meal.date is not None and meal.date != before:
                    self._tell_moved(places, trip, meal)
            self._set_roles(places, trip, meal, body)
            self.office._log(places, organiser, "changed a meal in the meal plan", trip=trip)
            return {}

    def _tell_moved(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        day = datetime.strptime(meal.date, "%Y-%m-%d")
        new_date = f"{day:%A} {day.day} {day:%B %Y}"
        for booking in trip.going:
            had_skipped = booking.member_id in meal.skipped
            if had_skipped:
                meal.skipped.remove(booking.member_id)
            again = "Please tell us again if you will not eat it.\n\n" if had_skipped else ""
            places.notices.append(Notice(words.MOVED, booking.member_id, trip.id,
                                         {"meal_name": meal.name, "new_date": new_date, "again": again}))

    def remove_meal(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            self._plan_may_change(trip, places)
            self._plan(places, trip).meals.remove(meal)
            self.office._log(places, organiser, "removed a meal from the meal plan", trip=trip)
            return {}

    def _plan_may_change(self, trip: Trip, places: TripPlaces) -> None:
        if trip.cancelled:
            raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
        hours = self.office.settings.meals.lock_hours
        if places.now >= trip.starts_at - timedelta(hours=hours):
            raise Refusal(409, "The meal plan is locked now because the trip is close, so meals "
                               "and ingredients can no longer change.", "meals_locked")

    def _set_roles(self, places: TripPlaces, trip: Trip, meal: Meal, body: dict) -> None:
        for role in ROLE_KEYS:
            if role not in body:
                continue
            holder = read.member_or_none(body, role)
            if holder is not None and not trip.is_going(holder):
                raise Refusal(409, f"The {role} must be a member who is going on the trip.", f"{role}_not_going")
            setattr(meal, role, holder)

    # ----- reading -----------------------------------------------------------------------------

    def list_meals(self, caller: Caller, trip_id: int, query: dict | None = None) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meals = self.meals_in_order(places, trip, query)
            return {"meals": [self._view(places, trip, meal, viewer) for meal in meals]}

    def meals_in_order(self, places: TripPlaces, trip: Trip, query: dict | None = None) -> list[Meal]:
        plan = places.record.meal_plans.get(trip.id) or TripMeals()
        meals = sorted(plan.meals, key=lambda meal: (meal.date is None, meal.date or ""))
        if query and query.get("date"):
            day = checks.calendar_date(query["date"][0])
            meals = [meal for meal in meals if meal.date == day]
        return meals

    def _view(self, places: TripPlaces, trip: Trip, meal: Meal, viewer: Member) -> dict:
        record = places.record
        settings = self.office.settings.meals
        eating = rules.eaters(record, trip, meal)
        view = {"id": meal.id, "name": meal.name, "kind": meal.kind, "cook": meal.cook, "shopper": meal.shopper, "date": meal.date,
                "cook_name": self._name_seen(record, meal.cook, viewer),
                "shopper_name": self._name_seen(record, meal.shopper, viewer),
                "ingredients": [i.to_dict() for i in meal.ingredients],
                "variants": {diet: [i.to_dict() for i in items] for diet, items in meal.variants.items()},
                "headcount": len(eating)}
        if trip.is_going(viewer.id):
            view["eating"] = viewer.id not in meal.skipped
            closes = self._answer_by(meal, viewer, places)
            view["answer_by"] = write_time(closes) if closes else None
        if viewer.organiser or viewer.id == meal.cook:
            view["diets"] = rules.diet_counts(eating)
            view["allergy_flags"] = rules.allergy_flags(eating, meal, settings)
        if viewer.organiser:
            view["people"] = [{"member_id": e.member_id, "name": record.member(e.member_id).name,
                               "diet": e.diet, "allergies": list(e.allergies)}
                              for e in eating if not e.is_guest]
        return view

    @staticmethod
    def _name_seen(record, member_id: int | None, viewer: Member) -> str | None:
        if member_id is None:
            return None
        member = record.member(member_id)
        if member is None:
            return "Former member"
        return member.name if viewer.organiser else member.short_name

    def _plan(self, places: TripPlaces, trip: Trip) -> TripMeals:
        return places.record.meal_plans.setdefault(trip.id, TripMeals())

    def _meal(self, places: TripPlaces, trip: Trip, meal_id: int) -> Meal:
        meal = (places.record.meal_plans.get(trip.id) or TripMeals()).meal(meal_id)
        if meal is None:
            raise not_found("meal")
        return meal

    def volunteer(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            role = body.get("role")
            if role not in ROLE_KEYS:
                raise bad_request("The role must be cook or shopper.", "role_bad")
            volunteering = body.get("volunteer", True)
            if not isinstance(volunteering, bool):
                raise bad_request("Volunteer must be true or false.", "volunteer_bad")
            if trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            if trip.has_started(places.now):
                raise Refusal(409, "That trip has already started.", "trip_started")
            if not trip.is_going(member.id):
                raise Refusal(409, "Only a member who is going on the trip can take a job.", "not_going")
            holder = getattr(meal, role)
            if not volunteering:
                if holder == member.id:
                    setattr(meal, role, None)
                return {}
            if holder is not None and holder != member.id:
                raise Refusal(409, f"Someone else is already the {role} for that meal.", f"{role}_taken")
            if holder is None:
                setattr(meal, role, member.id)
                if role == "cook":
                    self._send_brief(places, trip, meal)
            return {}

    def brief(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            if not member.organiser and member.id != meal.cook:
                raise organisers_only()
            if meal.cook is None:
                raise Refusal(409, "That meal has no cook yet.", "no_cook")
            self._send_brief(places, trip, meal)
            return {}

    def _send_brief(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        """Tell the cook how many eat and what to avoid: numbers and words, never who."""
        eating = rules.eaters(places.record, trip, meal)
        lines = [f"Eating: {len(eating)}"]
        counts = rules.diet_counts(eating)
        lines += [f"{diet}: {counts[diet]}" for diet in sorted(counts)]
        allergies = sorted({a for person in eating for a in person.allergies})
        lines.append("Allergies: " + (", ".join(allergies) if allergies else "none"))
        places.notices.append(Notice(words.COOK_BRIEF, meal.cook, trip.id,
                                     {"meal_name": meal.name, "brief": "\n".join(lines)}))

    # ----- the menu by mail ---------------------------------------------------------------------

    def send_menu(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            who = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not who.organiser and trip.leader_id != who.id:
                raise organisers_only()
            extra = None
            if isinstance(body, dict) and "text" in body:
                extra = body["text"]
                if not isinstance(extra, str) or not 1 <= len(extra.strip()) <= 500:
                    raise bad_request("The text must be 1 to 500 characters.", "text_bad")
                extra = extra.strip()
            self.office._intend(places, who, "sent the menu of a trip", trip=trip)
            self._refuse_menu_without_meals(places, trip, cancelled=True)
            sent = 0
            for booking in trip.going:
                reader = places.record.member(booking.member_id)
                if reader is None or reader.forgotten:
                    continue
                if reader.id == who.id and not who.own_copies:
                    continue
                menu = self._menu_text(places, trip, reader)
                places.notices.append(Notice(words.MENU, reader.id, trip.id,
                                             {"menu": f"{extra}\n\n{menu}" if extra else menu}))
                sent += 1
            if sent:
                self.office._log_call(places, who, "sent the menu of a trip", trip=trip)
            return {"sent": sent}

    def show_menu(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            who = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not who.organiser and not trip.is_going(who.id):
                raise Refusal(403, "Only an organiser or someone going can see the menu.", "not_allowed")
            self._refuse_menu_without_meals(places, trip)
            return {"text": self._menu_text(places, trip, who)}

    @staticmethod
    def _refuse_menu_without_meals(places: TripPlaces, trip: Trip, cancelled: bool = False) -> None:
        if cancelled and trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its menu is not sent.", "trip_cancelled")
        if not (places.record.meal_plans.get(trip.id) or TripMeals()).meals:
            raise Refusal(409, "This trip has no meals yet, so there is no menu.", "no_meals")

    def _menu_text(self, places: TripPlaces, trip: Trip, reader: Member) -> str:
        record = places.record
        zone = member_zone(reader, self.office.settings.zone)
        label = f" ({reader.timezone})" if reader.timezone else ""
        lines = []
        for meal in self.meals_in_order(places, trip):
            line = ""
            if meal.date:
                day = datetime.strptime(meal.date, "%Y-%m-%d")
                line = f"{day:%A} {day.day} {day:%B %Y}: "
            line += f"{meal.name} ({meal.kind}), "
            if meal.cook is None:
                line += "no cook yet"
            else:
                cook = record.member(meal.cook)
                line += "cook " + (cook.short_name if cook else "Former member")
            if reader.id in meal.skipped:
                line += " - not for you"
            lines.append(line)
            closes = self._answer_by(meal, reader, places)
            if closes is not None and places.now < closes:
                lines.append("Answer by " + club_time_text(closes, zone) + label)
        allergies = set()
        for booking in trip.going:
            allergies.update((record.diets.get(booking.member_id) or Diet()).allergies)
            for guest in booking.guests:
                allergies.update(guest.allergies)
        lines.append("Allergies: " + (", ".join(sorted(allergies)) if allergies else "none"))
        return "\n".join(lines)

    # ----- skipping a meal ---------------------------------------------------------------------

    def _answer_by(self, meal: Meal, member: Member, places: TripPlaces):
        """From when this member's answer is refused: the start of the meal's date where they are."""
        if not self.office.settings.meal_answers_close_day_before or not meal.date:
            return None
        zone = member_zone(member, self.office.settings.zone)
        day = datetime.strptime(meal.date, "%Y-%m-%d").date()
        return datetime.combine(day, time(0, 0), tzinfo=zone).astimezone(timezone.utc)

    def set_attendance(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating, true or false.")
            for_other = body.get("member_id") not in (None, member.id)
            if for_other:
                if not member.organiser:
                    raise Refusal(403, "Only an organiser can answer for someone else.", "organisers_only")
                target = places.record.member(body["member_id"]) if isinstance(body["member_id"], int) else None
                if target is None or not target.active:
                    raise not_found("member")
                member = target
            if not trip.is_going(member.id):
                raise Refusal(409, "Only a member who is going on the trip can say whether they are eating.",
                              "not_going")
            closes = None if for_other else self._answer_by(meal, member, places)
            if closes is not None and places.now >= closes:
                raise Refusal(409, "The time to say whether you are eating this meal has passed.",
                              "answers_closed")
            if eating and member.id in meal.skipped:
                meal.skipped.remove(member.id)
            elif not eating and member.id not in meal.skipped:
                meal.skipped.append(member.id)
            return {"eating": eating}

    # ----- shopping --------------------------------------------------------------------

    def shopping(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            shopped = plan.shopped
            reply = {"items": rules.lines(needs), "headcount": trip.people_going(), "shopped": shopped is not None}
            if shopped is not None:
                reply["bought"] = _bought_lines(shopped, needs)
                reply["top_up"] = rules.lines(rules.top_up(needs, shopped.bought))
            return reply

    def shopping_done(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            who = self.office._who(places, caller)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            bought = {key: line["quantity"] for key, line in needs.items()}
            if "bought" in body:
                bought = _read_bought(body["bought"])
            before = plan.shopped.cost_id if plan.shopped else None
            cost_id = before
            if body.get("amount") is not None:
                cost_id = self.office._budget(places).record_shopping(trip, who, body["amount"], before)
            plan.shopped = Shopped(_when(places), who.id, bought, cost_id=cost_id)
            self.office._log(places, who, "marked the shopping done", trip=trip)
            return {"cost_id": cost_id} if body.get("amount") is not None else {}

    def print_sheet(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            lines = "\n".join(f"{line['item']}: {line['quantity']} {line['unit']}" for line in rules.lines(needs))
            _, text = self.office.post.wording.write(
                words.SHEET, {"trip_title": trip.title, "going": trip.people_going(), "lines": lines})
            return {"text": text.strip("\n")}

    def _shopping_access(self, places: TripPlaces, caller: Caller, trip_id: int) -> tuple[Trip, TripMeals]:
        who = self.office._who(places, caller)
        trip = self.office._trip(trip_id)
        plan = places.record.meal_plans.get(trip.id) or TripMeals()
        if not who.organiser and not any(meal.shopper == who.id for meal in plan.meals):
            raise organisers_only()
        return trip, plan


def _when(places: TripPlaces) -> str:
    from .clock import write_time
    return write_time(places.now)


def _read_bought(raw: object) -> dict[str, float]:
    if not isinstance(raw, list):
        raise bad_request("What was bought must be a list of items, quantities and units.")
    bought = {}
    for entry in raw:
        if (not isinstance(entry, dict) or not isinstance(entry.get("item"), str)
                or entry.get("unit") not in ("g", "ml", "each")
                or isinstance(entry.get("quantity"), bool) or not isinstance(entry.get("quantity"), (int, float))):
            raise bad_request("Each item bought needs an item, a quantity and a unit.")
        bought[f"{entry['item'].strip().lower()}|{entry['unit']}"] = entry["quantity"]
    return bought


def _bought_lines(shopped: Shopped, needs: dict) -> list[dict]:
    lines = []
    for key, quantity in sorted(shopped.bought.items()):
        item, unit = key.rsplit("|", 1)
        lines.append({"item": item, "quantity": quantity, "unit": unit})
    return lines
