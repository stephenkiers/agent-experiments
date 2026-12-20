"""The meal planner's door: the calls for meals, diets, skips and shopping.

It borrows the club office's one lock and its way of knowing who is asking, so a meal change
is saved, logged and followed by the due work in the same way as any other change. The rules
themselves are in `meal_rules`, the reading of requests in `meal_input`.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from . import checks
from . import meal_input as read
from . import meal_rules as rules
from . import meal_words as words
from .clock import write_time
from .meal_records import Diet, Meal, Shopped, TripMeals
from .notices import Notice
from .office import Caller, ClubOffice
from .places import TripPlaces
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found, organisers_only
from .zones import member_zone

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
            ("POST", r"/trips/(\d+)/meals/(\d+)/attendance", lambda caller, body, query, trip_id, meal_id: self.set_attendance(caller, trip_id, meal_id, body)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/volunteer", lambda caller, body, query, trip_id, meal_id: self.volunteer(caller, trip_id, meal_id, body)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/brief", lambda caller, body, query, trip_id, meal_id: self.brief(caller, trip_id, meal_id)),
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
                diet = read.diet(body, "diet", self.office.settings.meals)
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
                        read.variants(body.get("variants", {}), settings),
                        date=read.day_or_none(body.get("date")))
            if not meal.name:
                raise bad_request("Please give the meal a name.")
            self._set_roles(places, trip, meal, body)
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
            new_date = read.day_or_none(body["date"]) if "date" in body else meal.date
            if "name" in body:
                meal.name = checks.text(body, "name", "meal name") or meal.name
            if "kind" in body:
                meal.kind = read.kind(body, settings)
            if "ingredients" in body:
                meal.ingredients = read.ingredients(body["ingredients"], settings)
            if "variants" in body:
                meal.variants = read.variants(body["variants"], settings)
            self._set_roles(places, trip, meal, body)
            old_date, meal.date = meal.date, new_date  # last, so that a refused request never moves the meal
            if old_date is not None and new_date is not None and new_date != old_date:
                self._tell_moved(places, trip, meal)
            self.office._log(places, organiser, "changed a meal in the meal plan", trip=trip)
            return {}

    def _tell_moved(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        """Tell everyone going of the new day. Those who were out of the meal had answered for
        another day, so they count as eating again and are asked to answer afresh."""
        day = date.fromisoformat(meal.date)
        day_text = f"{day:%A} {day.day} {day:%B %Y}"
        for booking in trip.going:
            member = places.record.member(booking.member_id)
            if member is None or not member.active:
                continue
            again = "Please tell us again if you will not eat it.\n\n" if member.id in meal.skipped else ""
            places.notices.append(Notice(words.MOVED, member.id, trip.id,
                                         {"meal_name": meal.name, "day": day_text, "again": again}))
        meal.skipped.clear()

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

    def list_meals(self, caller: Caller, trip_id: int, query: dict) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meals = meals_in_order(places.record, trip)
            if "date" in query:
                wanted = [read.day(value) for value in query["date"]]
                meals = [meal for meal in meals if meal.date in wanted]
            return {"meals": [self._view(places, trip, meal, viewer) for meal in meals]}

    def _view(self, places: TripPlaces, trip: Trip, meal: Meal, viewer: Member) -> dict:
        record = places.record
        settings = self.office.settings.meals
        eating = rules.eaters(record, trip, meal)
        view = {"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date, "cook": meal.cook, "shopper": meal.shopper,
                "cook_name": job_name(record, meal.cook, viewer),
                "shopper_name": job_name(record, meal.shopper, viewer),
                "ingredients": [i.to_dict() for i in meal.ingredients],
                "variants": {diet: [i.to_dict() for i in items] for diet, items in meal.variants.items()},
                "headcount": len(eating)}
        if trip.is_going(viewer.id):
            view["eating"] = viewer.id not in meal.skipped
            closes = self._answers_close_at(meal, viewer)
            view["answer_by"] = None if closes is None else write_time(closes)
        if viewer.organiser or viewer.id == meal.cook:
            view["diets"] = rules.diet_counts(eating)
            view["allergy_flags"] = rules.allergy_flags(eating, meal, settings)
        if viewer.organiser:
            view["people"] = [{"member_id": e.member_id, "name": record.member(e.member_id).name,
                               "diet": e.diet, "allergies": list(e.allergies)}
                              for e in eating if not e.is_guest]
        return view

    def _plan(self, places: TripPlaces, trip: Trip) -> TripMeals:
        return places.record.meal_plans.setdefault(trip.id, TripMeals())

    def _meal(self, places: TripPlaces, trip: Trip, meal_id: int) -> Meal:
        meal = (places.record.meal_plans.get(trip.id) or TripMeals()).meal(meal_id)
        if meal is None:
            raise not_found("meal")
        return meal

    # ----- skipping a meal ---------------------------------------------------------------------

    def set_attendance(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as places:
            asker = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            member, by_organiser = self._answering_for(places, asker, body)
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating, true or false.")
            if not trip.is_going(member.id):
                raise Refusal(409, "Only a member who is going on the trip can say whether they are eating.",
                              "not_going")
            if not by_organiser:
                closes = self._answers_close_at(meal, member)
                if closes is not None and places.now >= closes:
                    raise Refusal(409, "Answers for this meal closed at the end of the day before it.",
                                  "answers_closed")
            elif member.id != asker.id:
                self.office._log(places, asker, "changed whether a member is eating a meal",
                                 member=member, trip=trip)
            if eating and member.id in meal.skipped:
                meal.skipped.remove(member.id)
            elif not eating and member.id not in meal.skipped:
                meal.skipped.append(member.id)
            return {"eating": eating}

    def _answering_for(self, places: TripPlaces, asker: Member, body: dict) -> tuple[Member, bool]:
        """Whose answer this is, and whether an organiser is setting it, which may be done at any
        time. Only an organiser may name someone else."""
        named = body.get("member_id")
        if named is None:
            return asker, False
        if isinstance(named, bool) or not isinstance(named, int):
            raise bad_request("A member must be given by member number.")
        if not asker.organiser:
            if named != asker.id:
                raise organisers_only()
            return asker, False
        member = places.record.member(named)
        if member is None:
            raise not_found("member")
        return member, True

    def _answers_close_at(self, meal: Meal, member: Member) -> datetime | None:
        """The midnight that begins the meal's date in the member's zone, from which their answer
        is refused; None when the setting is off or the meal has no date."""
        if not self.office.settings.meals.answers_close_day_before or meal.date is None:
            return None
        day = date.fromisoformat(meal.date)
        zone = member_zone(member, self.office.settings)
        try:
            return datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(timezone.utc)
        except OverflowError:  # the first day of the calendar
            return datetime.min.replace(tzinfo=timezone.utc)

    # ----- taking a job ----------------------------------------------------------------

    def volunteer(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        """A member going on the trip takes the cook's or shopper's job, or gives it up.
        The meal plan's lock does not apply: who cooks and shops may still change."""
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            role = body.get("role")
            if role not in ROLE_KEYS:
                raise bad_request('Please choose a job, either "cook" or "shopper".')
            wanted = body.get("volunteer", True)
            if not isinstance(wanted, bool):
                raise bad_request("Please say whether you are volunteering, true or false.")
            if trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            if trip.has_started(places.now):
                raise Refusal(409, "That trip has already started, so meal jobs can no longer change.",
                              "trip_started")
            if not trip.is_going(member.id):
                raise Refusal(409, "Only a member who is going on the trip can take a meal job.", "not_going")
            holder = getattr(meal, role)
            if wanted:
                if holder is not None and holder != member.id:
                    raise Refusal(409, f"Someone else is already the {role} for that meal.", f"{role}_taken")
                setattr(meal, role, member.id)
                if role == "cook" and holder is None:  # they have just taken the job
                    self._tell_cook(places, trip, meal)
            elif holder == member.id:
                setattr(meal, role, None)
            return {}

    # ----- what to cook for ------------------------------------------------------------

    def brief(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            if not member.organiser and member.id != meal.cook:
                raise Refusal(403, "Only an organiser or the meal's cook can ask for that.", "not_cook")
            if trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            if meal.cook is None:
                raise Refusal(409, "That meal has no cook yet.", "no_cook")
            self._tell_cook(places, trip, meal)
            return {}

    def _tell_cook(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        """Numbers and allergy words only: never who has what."""
        eating = rules.eaters(places.record, trip, meal)
        allergies = sorted({allergy for person in eating for allergy in person.allergies})
        numbers = [f"Eating: {len(eating)}"]
        numbers += [f"{diet}: {count}" for diet, count in sorted(rules.diet_counts(eating).items())]
        numbers.append(f"Allergies: {', '.join(allergies) or 'none'}")
        places.notices.append(Notice(words.COOK, meal.cook, trip.id,
                                     {"meal_name": meal.name, "numbers": "\n".join(numbers)}))

    # ----- shopping --------------------------------------------------------------------

    def shopping(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            shopped = plan.shopped
            reply = {"items": rules.lines(needs), "headcount": trip.places_taken(), "shopped": shopped is not None}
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
            reply = {}
            if body.get("amount") is not None:  # first, so that a refusal leaves the shopping not done
                reply["cost_id"] = self.office._budget(places).record_shopping(trip, who, body["amount"])
            plan.shopped = Shopped(_when(places), who.id, bought)
            self.office._log(places, who, "marked the shopping done", trip=trip)
            return reply

    def print_sheet(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            lines = "\n".join(f"{line['item']}: {line['quantity']} {line['unit']}" for line in rules.lines(needs))
            _, text = self.office.post.wording.write(
                words.SHEET, {"trip_title": trip.title, "going": trip.places_taken(), "lines": lines})
            return {"text": text.strip("\n")}

    def _shopping_access(self, places: TripPlaces, caller: Caller, trip_id: int) -> tuple[Trip, TripMeals]:
        who = self.office._who(places, caller)
        trip = self.office._trip(trip_id)
        plan = places.record.meal_plans.get(trip.id) or TripMeals()
        if not who.organiser and not any(meal.shopper == who.id for meal in plan.meals):
            raise organisers_only()
        return trip, plan


def meals_in_order(record: ClubRecord, trip: Trip) -> list[Meal]:
    """By date, undated last; otherwise in the order they were added."""
    plan = record.meal_plans.get(trip.id) or TripMeals()
    return sorted(plan.meals, key=lambda meal: (meal.date is None, meal.date or ""))  # stable


def job_name(record: ClubRecord, member_id: int | None, viewer: Member) -> str | None:
    member = record.member(member_id) if member_id is not None else None
    return viewer.name_of(member) if member else None


def _when(places: TripPlaces) -> str:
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
