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
from copy import deepcopy
from dataclasses import replace
from typing import Iterator

from . import checks
from . import meal_input as read
from . import notices as tell
from .access import AccessRecord, Doorkeeper
from .cabins import settle_all
from .budget import TripBudget
from .cabin_records import Hut
from .clock import Clock, write_time
from .meal_records import Meal, TripMeals
from .membership import active_organiser, add_member, correct_member
from .money import parse_rate
from .notices import Notice
from .places import TripPlaces
from .post import Post
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found, organisers_only
from .settings import ClubSettings, ServerSettings
from .settling import load_rules
from .storage import Storage
from .timed_work import do_what_is_due
from .views import my_trip, trip_in_full, trip_summary

LONGEST_MEETING_POINT = 200


class Caller:
    """Who a request says it comes from: a session, or an address header."""

    def __init__(self, bearer: str | None, header_email: str | None):
        self.bearer = bearer
        self.header_email = header_email


class ClubOffice:
    def __init__(self, record: ClubRecord, access: AccessRecord, settings: ClubSettings,
                 server: ServerSettings, storage: Storage, post: Post, clock: Clock):
        self.record = record
        self.access = access
        self.settings = settings
        self.server = server
        self.storage = storage
        self.post = post
        self.clock = clock
        self.rules = load_rules(server)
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
            places.notices.extend(settle_all(self.record, self.settings, places.now))  # cabins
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
                timezone=checks.time_zone(body),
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

    def change_member(self, caller: Caller, member_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None or not member.active:
                raise not_found("member")
            changes = {}
            if "email" in body:
                changes["email"] = checks.text(body, "email", "email address")
            if "name" in body:
                changes["name"] = checks.text(body, "name", "name")
            if "phone" in body:
                changes["phone"] = checks.text(body, "phone", "phone number", required=False) or ""
            if "timezone" in body:
                changes["timezone"] = checks.time_zone(body)
            if correct_member(self.record, member, changes):
                self._doorkeeper(places).forget_logins(member.id)
            self._log(places, organiser, "changed a member's details", member=member)
            return _own_details(member)

    # ----- a member's own details ----------------------------------------------------------------

    def show_me(self, caller: Caller) -> dict:
        with self._work() as places:
            return _own_details(self._who(places, caller))

    def change_me(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            if "timezone" in body:
                member.timezone = checks.time_zone(body)
            return _own_details(member)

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
                meeting_point=self._meeting_point(body) or "",
                reserve_limit=self._reserve_limit(body),
                time_set_at=places.now,
            )
            self.record.trips[trip.id] = trip
            self._log(places, organiser, "created a trip", trip=trip)
            return {"id": trip.id}

    def copy_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """A new trip with an old one's details and a new start, and its rooms or meals if asked for."""
        with self._work() as places:
            organiser = self._organiser(places, caller)
            source = self._trip(trip_id)
            starts_at = checks.time(body, "starts_at", "start time")
            if starts_at <= places.now:
                raise bad_request("The start time must be in the future.", "starts_at_past")
            wanted = _copy_extras(body)
            trip = Trip(
                id=self.record.next_trip_id(),
                title=source.title,
                starts_at=starts_at,
                places=source.places,
                created_by=organiser.id,
                contacts=list(source.contacts),
                meeting_point=source.meeting_point,
                reserve_limit=source.reserve_limit,
                time_set_at=places.now,
            )
            if "rooms" in wanted and source.hut and source.hut.rooms:
                trip.hut = Hut(rooms=[replace(room) for room in source.hut.rooms])
            self.record.trips[trip.id] = trip
            plan = self.record.meal_plans.get(source.id)
            if "meals" in wanted and plan and plan.meals:
                self.record.meal_plans[trip.id] = _fresh_meals(plan)
            self._log(places, organiser, "copied a trip", trip=trip)
            return {"id": trip.id}

    def change_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            title = self._title(body, required=False)
            starts_at = checks.time(body, "starts_at", "start time", required=False)
            new_places = checks.whole_number(body, "places", "number of places", required=False)
            contacts = self._contacts(body)
            meeting_point = self._meeting_point(body)
            reserve_limit = self._reserve_limit(body)
            details_changed = (title is not None and title != trip.title) or (
                starts_at is not None and starts_at != trip.starts_at)
            if starts_at is not None and starts_at != trip.starts_at:
                trip.time_set_at = places.now
            trip.title = title if title is not None else trip.title
            trip.starts_at = starts_at or trip.starts_at
            trip.contacts = contacts if contacts is not None else trip.contacts
            if meeting_point is not None:
                trip.meeting_point = meeting_point
            if "reserve_limit" in body:  # null takes the limit away
                trip.reserve_limit = reserve_limit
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

    def restore_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if trip.cancelled:
                if trip.has_started(places.now):
                    raise Refusal(409, "This trip's start time has passed, so it cannot be put back on.",
                                  "trip_started")
                places.restore(trip)
                self._log(places, organiser, "restored a cancelled trip", trip=trip)
            return {}

    def _title(self, body: dict, required: bool) -> str | None:
        title = checks.text(body, "title", "trip title", required)
        if title is not None and not title:
            raise bad_request("Please give the trip a title.", "title_required")
        return title

    def _meeting_point(self, body: dict) -> str | None:
        return checks.optional_line(body, "meeting_point", "meeting point", LONGEST_MEETING_POINT)

    def _reserve_limit(self, body: dict) -> int | None:
        return checks.whole_number(body, "reserve_limit", "waiting list limit", required=False)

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

    def my_trips(self, caller: Caller, date: list[str] | None = None) -> dict:
        """The trips still to come that the caller has a booking on, cancelled ones left out.
        With `date`, only those starting that day."""
        with self._work() as places:
            viewer = self._who(places, caller)
            day = None if date is None else checks.day(date)
            trips = [trip for trip in self.record.trips.values()
                     if trip.is_open(places.now) and trip.booking_of(viewer.id)]
            trips.sort(key=lambda trip: (trip.starts_at, trip.id))
            entries = [my_trip(trip, viewer, places) for trip in trips]
            return {"trips": [entry for entry in entries if day is None or entry["date"] == day]}

    def show_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            return trip_in_full(trip, viewer, places)

    def trip_sheet(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            return {"text": self.post.sheet_text(self.record, trip, organiser)}

    def sign_up(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            guest_name = checks.text(body, "guest_name", "guest's name", required=False) or None
            guest_food = self._guest_food(body)
            trip = self._trip(trip_id)
            reply = places.sign_up(trip, member, guest_name, for_someone_else, guest_food)
            if for_someone_else:
                self._log(places, asker, "signed up a member", member=member, trip=trip)
            return reply

    def _guest_food(self, body: dict) -> dict:
        """The guest's diet and allergies, as far as the request gives them."""
        given = {}
        if "guest_diet" in body:
            given["guest_diet"] = read.diet(body, "guest_diet", self.settings.meals)
        if "guest_allergies" in body:
            given["guest_allergies"] = read.words(body["guest_allergies"], "guest's allergies")
        return given

    def drop_out(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            trip = self._trip(trip_id)
            booking = trip.booking_of(member.id)
            ahead = [b.member_id for b in trip.going[:trip.going.index(booking)]] if booking in trip.going else []
            late = trip.is_going(member.id) and places.in_late_window(trip)
            heads = booking.seats if booking else 1
            reply = places.drop_out(trip, member, for_someone_else)
            if late:
                self._budget(places).note_late_drop(trip, member.id, heads, ahead)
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

    # ----- for organisers: numbers for the committee -----------------------------------------------

    def rates(self, caller: Caller) -> dict:
        with self._work() as places:
            self._who(places, caller)
            return {"rates": {code: parse_rate(rate)[1]
                              for code, rate in self.settings.exchange_rates.items()}}

    def stats(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            upcoming = [trip for trip in self.record.trips.values() if trip.is_open(places.now)]
            return {
                "members": sum(member.active for member in self.record.members.values()),
                "upcoming_trips": len(upcoming),
                "places": sum(trip.places for trip in upcoming),
                "places_taken": sum(trip.places_taken() for trip in upcoming),
                "waiting": sum(len(trip.waiting) for trip in upcoming),
            }

    # ----- for organisers: the record --------------------------------------------------------------

    def export(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            record = self.record.to_dict()
            return {"exported_at": write_time(places.now), **record}

    def read_log(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return {"log": list(self.record.log)}

    def mail_failures(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return {"failures": list(self.record.mail_failures)}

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

    # ----- shared costs of a trip (see budget.py) ---------------------------------------------------

    def _budget(self, places: TripPlaces) -> TripBudget:
        return TripBudget(self.record, self.rules, places)

    def add_cost(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            by = self._who(places, caller)
            return self._budget(places).add_cost(self._trip(trip_id), by, body)

    def change_cost(self, caller: Caller, trip_id: int, cost_id: int, body: dict) -> dict:
        with self._work() as places:
            by = self._who(places, caller)
            return self._budget(places).change_cost(self._trip(trip_id), by, cost_id, body)

    def delete_cost(self, caller: Caller, trip_id: int, cost_id: int) -> dict:
        with self._work() as places:
            by = self._who(places, caller)
            return self._budget(places).delete_cost(self._trip(trip_id), by, cost_id)

    def list_costs(self, caller: Caller, trip_id: int, category: list[str] | None = None) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            return self._budget(places).list_costs(self._trip(trip_id), viewer, category)

    def read_cost_log(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return self._budget(places).change_record(self._trip(trip_id))

    def charge_beds(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            reply = self._budget(places).charge_beds(trip, organiser, body)
            self._log(places, organiser, "charged for the beds of a trip", trip=trip)
            return reply

    def settlement(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            return self._budget(places).settlement(self._trip(trip_id), viewer)

    def settle_costs(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if self._budget(places).settle(trip, body):
                self._log(places, organiser, "settled the costs of a trip", trip=trip)
            return {}

    def mark_paid(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            by = self._who(places, caller)
            trip = self._trip(trip_id)
            payer = self._budget(places).mark_paid(trip, by, body)
            if payer is not None and payer != by.id:
                self._log(places, by, "marked a payment as made", member=self.record.member(payer), trip=trip)
            return {}

    def reopen_costs(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if self._budget(places).reopen(trip):
                self._log(places, organiser, "reopened the costs of a trip", trip=trip)
            return {}


def _own_details(member: Member) -> dict:
    return {"id": member.id, "name": member.name, "email": member.email, "phone": member.phone,
            "organiser": member.organiser, "timezone": member.timezone}


def _copy_extras(body: dict) -> list[str]:
    """What a copy takes besides the trip's details; nothing when `with` is left out."""
    if "with" not in body:
        return []
    wanted = body["with"]
    if not isinstance(wanted, list) or not wanted or any(item not in ("rooms", "meals") for item in wanted):
        raise bad_request('"with" must be a list holding "rooms", "meals" or both.', "with_bad")
    return wanted


def _fresh_meals(plan: TripMeals) -> TripMeals:
    """The same food, numbered afresh: no date, cook, shopper, skips or shopping."""
    meals = [Meal(number, meal.name, meal.kind, deepcopy(meal.ingredients), deepcopy(meal.variants))
             for number, meal in enumerate(plan.meals, start=1)]
    return TripMeals(meals, next_id=len(meals) + 1)
