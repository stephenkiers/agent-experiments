"""The club office: the one door every request and every tick of the clock goes through.

Each piece of work happens under one lock: read the clock, apply the club's rules, do anything
that has fallen due, save to disk, and only then post the mail. The web layer calls these methods
and never touches the records itself.
"""

from __future__ import annotations

import json
import threading
import time as wall_clock
from contextlib import contextmanager
from typing import Iterator

from . import cabins, checks, costs, meals, money
from . import notices as tell
from .access import AccessRecord, Doorkeeper
from .clock import Clock, write_time
from .membership import active_organiser, add_member
from .notices import Notice
from .places import TripPlaces
from .post import Post
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found, organisers_only
from .settings import ClubSettings, ServerSettings
from .storage import Storage
from .timed_work import do_what_is_due
from .views import trip_in_full, trip_summary

LAZY_SAVE_SECONDS = 5.0  # used by tick(); nothing sets `_unsaved` today, so this is idle (it was undefined before)


class Caller:
    """Who a request says it comes from: a session, or an address header."""

    def __init__(self, bearer: str | None, header_email: str | None):
        self.bearer = bearer
        self.header_email = header_email


class ClubOffice:
    def __init__(self, record: ClubRecord, access: AccessRecord, settings: ClubSettings,
                 server: ServerSettings, storage: Storage, post: Post, clock: Clock,
                 splitter=None, planner=None):
        self.record = record
        self.access = access
        self.settings = settings
        self.server = server
        self.storage = storage
        self.post = post
        self.clock = clock
        self.splitter = splitter or money.split_evenly
        self.planner = planner or money.plan_payments
        self._lock = threading.Lock()
        self._last_saved = wall_clock.monotonic()
        self._unsaved = False

    # ----- one piece of work ---------------------------------------------------------------------

    @contextmanager
    def _work(self) -> Iterator[TripPlaces]:
        with self._lock:
            before = self._snapshot()
            places = TripPlaces(self.record, self.settings, self.clock.now(), [])
            do_what_is_due(places)  # the request sees the club as it stands now
            try:
                yield places
            except Refusal:
                self._finish(places, before)  # a refusal changes nothing, but due work still counts
                raise
            do_what_is_due(places)  # and whatever it set in motion happens at once
            self._finish(places, before)

    def _finish(self, places: TripPlaces, before: str) -> None:
        """Save, then post: a mail is never sent for a change that was not kept."""
        letters = self.post.write_letters(self.record, places.notices, places.now)
        if letters or self._snapshot() != before:
            self._save()
        if letters:
            failures_before = len(self.record.mail_failures)
            self.post.send_all(self.record, letters, places.now)
            if len(self.record.mail_failures) != failures_before:
                self._save()

    def _snapshot(self) -> str:
        return json.dumps([self.record.to_dict(), self.access.to_dict()], sort_keys=True)

    def _save(self) -> None:
        self.storage.save(self.record, self.access)

    def save_now(self) -> None:
        with self._lock:
            self.storage.save(self.record, self.access)

    def tick(self) -> None:
        """Called by the clock watcher a few times a second."""
        with self._work():
            pass
        if self._unsaved and wall_clock.monotonic() - self._last_saved >= LAZY_SAVE_SECONDS:
            self._unsaved = False
            self._last_saved = wall_clock.monotonic()
            self.save_now()

    # ----- logging in ------------------------------------------------------------------------------

    def ask_for_link(self, body: dict) -> dict:
        with self._work() as places:
            email = checks.text(body, "email", "email address") or ""
            return self._doorkeeper(places).ask_for_link(email, places.notices)

    def log_in(self, body: dict) -> dict:
        with self._work() as places:
            token = checks.text(body, "token", "login link") or ""
            return self._doorkeeper(places).log_in(token)

    def _doorkeeper(self, places: TripPlaces) -> Doorkeeper:
        return Doorkeeper(self.record, self.access, places.now, self.server.header_login)

    def _who(self, places: TripPlaces, caller: Caller) -> Member:
        return self._doorkeeper(places).who_is_asking(caller.bearer, caller.header_email)

    def _organiser(self, places: TripPlaces, caller: Caller) -> Member:
        member = self._who(places, caller)
        if not member.organiser:
            raise organisers_only()
        return member

    # ----- members -------------------------------------------------------------------------------

    def add_member(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = add_member(
                self.record,
                email=checks.text(body, "email", "email address") or "",
                name=checks.text(body, "name", "name") or "",
                phone=checks.text(body, "phone", "phone number", required=False) or "",
                organiser=checks.yes_or_no(body, "organiser", "organiser choice"),
            )
            self._log(places, organiser, "added a member", member=member)
            return {"id": member.id}

    def remove_member(self, caller: Caller, member_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None:
                raise not_found("member")
            if member.active:
                self._log(places, organiser, "removed a member", member=member)
                member.active = False
                places.free_places_of_removed_member(member)
            return {}

    # ----- trips: organisers -----------------------------------------------------------------------

    def create_trip(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = Trip(
                id=self.record.next_trip_id(),
                title=self._title(body, required=True),
                starts_at=checks.time(body, "starts_at", "start time"),
                places=checks.whole_number(body, "places", "number of places"),
                created_by=organiser.id,
                contacts=[organiser.id],
            )
            self.record.trips[trip.id] = trip
            self._log(places, organiser, "created a trip", trip=trip)
            return {"id": trip.id}

    def change_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            title = self._title(body, required=False)
            starts_at = checks.time(body, "starts_at", "start time", required=False)
            new_places = checks.whole_number(body, "places", "number of places", required=False)
            contacts = self._contacts(body)
            details_changed = (title is not None and title != trip.title) or (
                starts_at is not None and starts_at != trip.starts_at)
            trip.title = title if title is not None else trip.title
            trip.starts_at = starts_at or trip.starts_at
            trip.contacts = contacts if contacts is not None else trip.contacts
            if details_changed:
                self._tell_everyone_booked(places, trip, tell.CHANGED)
            if new_places is not None:
                places.change_places(trip, new_places)
            places.fill_free_places(trip)
            self._log(places, organiser, "changed a trip", trip=trip)
            return {}

    def cancel_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if not trip.cancelled:
                places.cancel(trip)
                self._log(places, organiser, "cancelled a trip", trip=trip)
            return {}

    def _title(self, body: dict, required: bool) -> str | None:
        title = checks.text(body, "title", "trip title", required)
        if title is not None and not title:
            raise bad_request("Please give the trip a title.", "title_required")
        return title

    def _contacts(self, body: dict) -> list[int] | None:
        contacts = checks.member_ids(body, "contacts", "trip contacts")
        if contacts is None:
            return None
        if any(active_organiser(self.record, member_id) is None for member_id in contacts):
            raise bad_request("Each trip contact must be one of the club's organisers.", "contact_not_organiser")
        return contacts

    def _tell_everyone_booked(self, places: TripPlaces, trip: Trip, kind: str) -> None:
        for booking in trip.going + trip.waiting:
            places.notices.append(Notice(kind, booking.member_id, trip.id))

    # ----- trips: anyone logged in ----------------------------------------------------------------

    def list_trips(self, caller: Caller, include_past: bool) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trips = [trip for trip in self.record.trips.values()
                     if include_past or not trip.has_started(places.now)]
            trips.sort(key=lambda trip: (trip.starts_at, trip.id))
            return {"trips": [trip_summary(trip, viewer, places) for trip in trips]}

    def show_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            return trip_in_full(trip, viewer, places)

    def sign_up(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            guest_name = checks.text(body, "guest_name", "guest's name", required=False) or None
            trip = self._trip(trip_id)
            reply = places.sign_up(trip, member, guest_name, for_someone_else)
            if guest_name:
                cabins.guest_added(trip, member.id)
            if for_someone_else:
                self._log(places, asker, "signed up a member", member=member, trip=trip)
            return reply

    def drop_out(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            trip = self._trip(trip_id)
            reply = places.drop_out(trip, member, for_someone_else)
            if for_someone_else:
                self._log(places, asker, "dropped out a member", member=member, trip=trip)
            return reply

    def accept(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            return places.accept(self._trip(trip_id), member)

    def _member_acted_for(self, asker: Member, body: dict) -> tuple[Member, bool]:
        """an organiser may act for a member; anyone else only for themselves."""
        member_id = body.get("member_id")
        if member_id is None or member_id == asker.id:
            return asker, False
        if isinstance(member_id, bool) or not isinstance(member_id, int):
            raise bad_request("The member must be given by their member number.", "member_id_bad")
        if not asker.organiser:
            raise Refusal(403, "You can only sign yourself up or drop yourself out.", "not_your_booking")
        member = self.record.member(member_id)
        if member is None or not member.active:
            raise not_found("member")
        return member, True

    def _trip(self, trip_id: int) -> Trip:
        trip = self.record.trips.get(trip_id)
        if trip is None:
            raise not_found("trip")
        return trip

    # ----- for organisers: the record --------------------------------------------------------------

    def export(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return {"exported_at": write_time(places.now), **self.record.to_dict()}

    def read_log(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return {"log": list(self.record.log)}

    def mail_failures(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return {"failures": list(self.record.mail_failures)}

    # ----- rooms and bunkmates -------------------------------------------------------------------

    def set_rooms(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            trip = self._trip(trip_id)
            cabins.refuse_unless_open(trip, places.now)
            cabins.replace_rooms(trip, cabins.parse_rooms(body))
            return {}

    def set_bunkmates(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            cabins.refuse_unless_open(trip, places.now)
            cabins.set_bunkmates(trip, self.record, member, body, self.settings.max_bunkmates)
            return {}

    def rooms_for(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            if viewer.organiser:
                return cabins.organiser_view(trip, self.record)
            return cabins.member_view(trip, self.record, viewer)

    def place_in_room(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            member_id = checks.whole_number(body, "member_id", "member number")
            room = body.get("room")
            if room is not None and not isinstance(room, str):
                raise bad_request("The room must be given by its name.", "room_bad")
            if self.record.member(member_id) is None:
                raise not_found("member")
            cabins.refuse_unless_open(trip, places.now)
            cabins.place(trip, self.record, member_id, room)
            return {}

    def keep_together(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            trip = self._trip(trip_id)
            cabins.refuse_unless_open(trip, places.now)
            cabins.keep_together(trip, self.record,
                                 checks.member_ids(body, "member_ids", "people to keep together") or [])
            return {}

    def apart(self, caller: Caller, trip_id: int, member_id: int) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            trip = self._trip(trip_id)
            cabins.refuse_unless_open(trip, places.now)
            cabins.apart(trip, member_id)
            return {}

    # ----- meals, diets and shopping -------------------------------------------------------------

    def add_meal(self, caller: Caller, trip_id: int, body: dict) -> tuple[int, dict]:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meals.refuse_if_locked(trip, self.settings, places.now)
            fields = meals.read_meal(body, self.settings, partial=False)
            roles = meals.read_roles(body)
            meals.check_roles(trip, roles)
            meal = meals.new_meal(trip, fields, roles)
            self._log(places, organiser, "added a meal", trip=trip)
            return 201, {"id": meal.id}

    def list_meals(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            return {"meals": [meals.meal_view(trip, meal, viewer, self.record, self.settings)
                              for meal in trip.meals]}

    def change_meal(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meal = meals.find(trip, meal_id)
            fields = meals.read_meal(body, self.settings, partial=True)
            roles = meals.read_roles(body)
            if fields:
                meals.refuse_if_locked(trip, self.settings, places.now)
            meals.check_roles(trip, roles)
            meals.update_meal(meal, fields, roles)
            self._log(places, organiser, "changed a meal", trip=trip)
            return {}

    def remove_meal(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meal = meals.find(trip, meal_id)
            meals.refuse_if_locked(trip, self.settings, places.now)
            trip.meals.remove(meal)
            self._log(places, organiser, "removed a meal", trip=trip)
            return {}

    def set_attendance(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            meal = meals.find(trip, meal_id)
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating, true or false.", "eating_bad")
            meals.set_eating(trip, meal, member, eating)
            return {"eating": eating}

    def set_diet(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            self.record.diets[member.id] = meals.read_diet(body, self.settings)
            return {}

    def get_diet(self, caller: Caller) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            entry = self.record.diet_of(member.id)
            return {"diet": entry["diet"], "allergies": list(entry["allergies"]), "notes": entry["notes"]}

    def shopping(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            meals.require_shopper(trip, member)
            return meals.shopping_view(trip, meals.shopping_lines(trip, self.record, self.settings))

    def shopping_done(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            meals.require_shopper(trip, member)
            meals.finish_shopping(trip, meals.shopping_lines(trip, self.record, self.settings))
            self._log(places, member, "finished the shopping", trip=trip)
            return meals.done_view(trip)

    def shopping_print(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            meals.require_shopper(trip, member)
            lines = meals.shopping_lines(trip, self.record, self.settings)
            return {"text": meals.sheet_text(trip, lines, self.post.wording)}

    # ----- trip costs ----------------------------------------------------------------------------

    def _cost_fields(self, body: dict, member: Member, partial: bool) -> dict:
        """The cost fields given in the body, checked. A member may only name themselves as payer."""
        fields: dict = {}
        if not partial or "description" in body:
            description = checks.text(body, "description", "description")
            if not description:
                raise bad_request("Please describe what the cost was for.", "description_required")
            fields["description"] = description
        if not partial or "amount" in body:
            if "amount" not in body:
                raise bad_request("Please give the amount.", "amount_required")
            pence = money.parse_amount(body["amount"])
            if pence <= 0:
                raise bad_request("The amount must be more than nothing.", "amount_not_positive")
            fields["amount_pence"] = pence
        if not partial or "paid_by" in body:
            paid_by = body.get("paid_by")
            if paid_by is None:
                paid_by = member.id
            if isinstance(paid_by, bool) or not isinstance(paid_by, int):
                raise bad_request("The person who paid must be given by their member number.", "paid_by_bad")
            if paid_by != member.id and not member.organiser:
                raise Refusal(403, "You can only record costs you paid yourself.", "not_your_cost")
            payer = self.record.member(paid_by)
            if payer is None or not payer.active:
                raise bad_request("Who paid must be a member of the club.", "paid_by_unknown")
            fields["paid_by"] = paid_by
        return fields

    def add_cost(self, caller: Caller, trip_id: int, body: dict) -> tuple[int, dict]:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            costs.refuse_if_settled(trip)
            costs.may_record(trip, member)
            cost = costs.add(trip, places.now, member, self._cost_fields(body, member, partial=False))
            return 201, {"id": cost.id}

    def list_costs(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            costs.may_see(trip, member)
            return costs.costs_view(trip, self.record, member.organiser)

    def cost_history(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return costs.history_view(self._trip(trip_id))

    def change_cost(self, caller: Caller, trip_id: int, cost_id: int, body: dict) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            costs.refuse_if_settled(trip)
            costs.may_record(trip, member)
            cost = costs.find(trip, cost_id)
            if not costs.may_change(trip, cost, member):
                raise Refusal(403, "You can only change costs you recorded.", "not_your_cost")
            costs.change(trip, places.now, member, cost, self._cost_fields(body, member, partial=True))
            return {}

    def remove_cost(self, caller: Caller, trip_id: int, cost_id: int) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            costs.refuse_if_settled(trip)
            costs.may_record(trip, member)
            cost = costs.find(trip, cost_id)
            if not costs.may_change(trip, cost, member):
                raise Refusal(403, "You can only delete costs you recorded.", "not_your_cost")
            costs.delete(trip, places.now, member, cost)
            return {}

    def settlement(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            costs.may_see(trip, member)
            fig = costs.figures(trip, self.record, self.splitter, self.planner)
            return costs.settlement_view(trip, self.record, fig, member)

    def settle(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if not trip.has_started(places.now):
                raise Refusal(409, "The trip has not started yet, so its costs cannot be settled.",
                              "trip_not_started")
            if not trip.settled:
                fig = costs.figures(trip, self.record, self.splitter, self.planner)
                trip.settled = True
                places.notices.extend(costs.settle_notices(trip, self.record, fig, self.settings.currency_symbol))
                self._log(places, organiser, "settled the costs of a trip", trip=trip)
            return {"settled": True}

    def reopen(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if trip.settled:
                trip.settled = False
                self._log(places, organiser, "reopened the costs of a trip", trip=trip)
            return {"settled": False}

    def _log(self, places: TripPlaces, by: Member, action: str, member: Member | None = None,
             trip: Trip | None = None) -> None:
        """what an organiser did, to whom and when."""
        self.record.log.append({
            "at": write_time(places.now),
            "by": by.email,
            "action": action,
            "member": member.email if member else None,
            "trip_id": trip.id if trip else None,
        })
