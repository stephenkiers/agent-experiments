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
import re
from zoneinfo import ZoneInfo
from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Callable, Iterator

from . import accounts
from . import checks
from . import meal_input
from . import notices as tell
from .access import AccessRecord, Doorkeeper
from .away import is_away, read_away, still_to_come
from .cabin_records import Hut
from .cabins import join_together, settle_all
from .forgetting import FORMER_ADDRESS, forget, refusal_for
from .headcount import read_cancel_if_short, read_leader_extra, read_decide_by, read_needs_at_least
from .deleting import delete_trip, refusal_to_delete
from .deposits import read_deposit, read_deposit_by
from .duties import read_duties, replace_duties
from .kit import read_kit, replace_kit
from .leaders import leaders_report, my_leading
from .ledger import Ledger
from .budget import TripBudget
from .budget_watch import read_budget
from .clock import Clock, member_zone, write_time
from .trip_days import first_day, last_day
from .meal_records import TripMeals
from .merging import merge_members
from .membership import active_organiser, add_member, addresses_of, change_details, checked_second_form, same_address
from .notices import Notice
from .opening import read_opens_on, watch
from .places import TripPlaces
from .questions import read_answers_by, read_questions, replace_questions
from .post import Post
from .records import DATE_DETAILS, ClubRecord, Member, Trip, TripMessage, same_name
from .register import register_counts
from .refusals import Refusal, bad_request, not_found, organisers_only
from .settings import ClubSettings, ServerSettings
from .settling import load_rules
from .storage import Storage
from .missing import ask_by_hand, words_missing
from .timed_work import do_what_is_due
from .walks import read_needs_trips, read_needs_trips_grade, walks_missing
from .trip_days import read_days
from .views import history_entry, my_trip, trip_in_full, trip_summary



def _days_on(day: str | None, days: int) -> str | None:
    """A YYYY-MM-DD day moved on by some days; None stays None."""
    if day is None or days == 0:
        return day
    try:
        return (date.fromisoformat(day) + timedelta(days=days)).isoformat()
    except OverflowError:
        raise bad_request("The repeats run past the last day the club can keep.", "repeat_bad")


def _one_value(query: dict, key: str) -> str | None:
    values = query.get(key)
    if values is None:
        return None
    if len(values) != 1:
        raise bad_request(f"Please give {key} once only.", f"{key}_bad")
    return values[0]


def _day(query: dict, key: str) -> date | None:
    value = _one_value(query, key)
    if value is None:
        return None
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise bad_request(f"{key} must be a day written as YYYY-MM-DD, such as 2027-05-01.", f"{key}_bad")


def _number(query: dict, key: str, what: str) -> int | None:
    value = _one_value(query, key)
    if value is None:
        return None
    if not re.fullmatch(r"[0-9]{1,18}", value):
        raise bad_request(f"{what} must be a whole number.", f"{key}_bad")
    return int(value)


def _trip_filter(query: dict) -> int | None:
    value = _one_value(query, "trip_id")
    if value is None:
        return None
    if not re.fullmatch(r"-?[0-9]{1,18}", value):
        raise bad_request("trip_id must be a whole number.", "trip_id_bad")
    return int(value)


class _Finding:
    """What GET /trips was asked to find, beyond grade, series, for_me and past."""

    def __init__(self):
        self.start = self.end = None
        self.words: list[str] = []
        self.leader = self.limit = None
        self.after: Trip | None = None
        self.free = False

    @classmethod
    def read(cls, query: dict, record: ClubRecord) -> "_Finding":
        found = cls()
        found.start, found.end = _day(query, "from"), _day(query, "to")
        if found.start and found.end and found.start > found.end:
            raise bad_request("from must not be later than to.", "from_after_to")
        found.words = " ".join(query.get("q", [])).casefold().split()
        found.leader = _number(query, "leader", "The leader")
        free = _one_value(query, "free")
        if free is not None and free != "1":
            raise bad_request("free can only be 1.", "free_bad")
        found.free = free == "1"
        found.limit = _number(query, "limit", "The limit")
        if found.limit is not None and not 1 <= found.limit <= 100:
            raise bad_request("The limit must be a whole number from 1 to 100.", "limit_bad")
        after = _number(query, "after", "after")
        if after is not None:
            found.after = record.trips.get(after)
            if found.after is None:
                raise bad_request("after must be the number of a trip.", "after_bad")
        return found

    def accepts(self, trip: Trip, viewer: Member, zone: tzinfo, places: TripPlaces) -> bool:
        if self.leader is not None and trip.leader_id != self.leader:
            return False
        if self.start or self.end:
            if self.start and last_day(trip, zone) < self.start:
                return False
            if self.end and first_day(trip, zone) > self.end:
                return False
        text = f"{trip.title}\n{trip.meeting_point or ''}".casefold()
        if any(word not in text for word in self.words):
            return False
        return not self.free or places.would_go_at_once(trip, viewer, viewer.organiser)


def _same_clock_time(start: datetime, days: int, zone: tzinfo) -> datetime:
    """The start moved on by whole days of the calendar in `zone`, at the same clock time there."""
    if days == 0:
        return start
    local = start.astimezone(zone).replace(tzinfo=None)
    try:
        moved = local + timedelta(days=days)
        return moved.replace(tzinfo=zone).astimezone(timezone.utc)
    except OverflowError:
        raise bad_request("The repeats run past the last day the club can keep.", "repeat_bad")


MOST_SIGNED_UP_AT_ONCE = 30


class Caller:
    """Who a request says it comes from: a session, or an address header."""

    def __init__(self, bearer: str | None, header_email: str | None):
        self.bearer = bearer
        self.header_email = header_email


def _refuse_too_many_kept(kept: int, total: int) -> None:
    if kept > total:
        raise bad_request("More places cannot be kept back than the trip has.", "places_kept_too_many")


def _own_details(member: Member, places: TripPlaces) -> dict:
    return {"away": still_to_come(member, places.now, places.settings), "id": member.id, "name": member.name, "email": member.email, "phone": member.phone,
            "organiser": member.organiser, "timezone": member.timezone, "known_as": member.known_as,
            "second_email": member.second_email, "own_copies": member.own_copies,
            "emergency": dict(member.emergency) if member.emergency else None}


def _standing_words(reply: dict) -> str:
    if reply.get("status") == "going":
        return "You are going."
    return f"You are on the waiting list, number {reply.get('position')}."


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
            self.post.forget_old_mail(self.record, places.now)
            self._end_gives(places)
            do_what_is_due(places)  # the request sees the club as it stands now
            self._end_gives(places)
            first_new = len(places.notices)
            try:
                yield places
            except Refusal:
                self._finish(places, before)  # a refusal changes nothing, but due work still counts
                raise
            called = len(places.notices)
            do_what_is_due(places)  # and whatever it set in motion happens at once
            self._end_gives(places)
            for notice in places.notices[first_new:called]:  # a member's own copy is for who made the call
                if notice.by is None and not notice.to_contacts and notice.kind in tell.CALLER_BY_DEFAULT:
                    notice.by = places.actor
            for notice in places.notices[first_new:]:  # what this call caused is told as its caller's doing
                if notice.by is None and notice.to_contacts and notice.kind in tell.NOT_TO_CAUSER:
                    notice.by = places.actor
            places.notices.extend(settle_all(self.record, self.settings, places.now))  # cabins
            self._finish(places, before)

    def _end_gives(self, places: TripPlaces) -> None:
        for trip in self.record.trips.values():
            places.tidy_gives(trip)

    def _finish(self, places: TripPlaces, before: str) -> None:
        """Save, then post: a mail is never sent for a change that was not kept."""
        letters = self.post.write_letters(self.record, places.notices, places.now)
        if letters or self._snapshot() != before:
            self._save()
        if letters:
            after_sending = self._snapshot()
            self.post.send_all(self.record, letters, places.now)
            if self._snapshot() != after_sending:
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
        member = self._doorkeeper(places).who_is_asking(caller.bearer, caller.header_email)
        places.actor = member.id
        return member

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
                timezone=checks.time_zone(body, "timezone"),
                known_as=checks.known_as(body) if "known_as" in body else None,
                second_email=checked_second_form(body.get("second_email")),
            )
            self._log(places, organiser, "added a member", member=member)
            return {"id": member.id}

    def change_member(self, caller: Caller, member_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None or not member.active:
                raise not_found("member")
            changes = {}
            if "email" in body:
                changes["email"] = checks.text(body, "email", "email address") or ""
            if "name" in body:
                changes["name"] = checks.text(body, "name", "name") or ""
            if "phone" in body:
                changes["phone"] = checks.text(body, "phone", "phone number", required=False) or ""
            if "timezone" in body:
                changes["timezone"] = checks.time_zone(body, "timezone")
            if "known_as" in body:
                changes["known_as"] = checks.known_as(body)
            if "second_email" in body:
                changes["second_email"] = body["second_email"]
            old_address = same_address(member.email)
            old_second = member.second_email
            change_details(self.record, member, changes)
            self._drop_links_to_old_second(member, old_second)
            if same_address(member.email) != old_address:
                # Links already mailed to the old address must stop working.
                self.access.links = {token: link for token, link in self.access.links.items()
                                     if link["member_id"] != member.id}
            if changes:
                self._log(places, organiser, "changed a member's details", member=member)
            return {}

    def _drop_links_to_old_second(self, member: Member, old_second: str | None) -> None:
        """A link mailed to a second address that is changed or cleared logs nobody in any more."""
        if old_second and (member.second_email is None
                           or same_address(member.second_email) != same_address(old_second)):
            gone = same_address(old_second)
            self.access.links = {token: link for token, link in self.access.links.items()
                                 if not (link["member_id"] == member.id
                                         and same_address(link.get("address") or "") == gone)}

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

    def forget_member(self, caller: Caller, member_id: int) -> dict:
        """Somebody who has left, and asks to be forgotten: see forgetting.py."""
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None and member_id not in self.record.merged_away:
                raise not_found("member")
            with self._refusal_logged(places, organiser, "forgot a member", member_email=FORMER_ADDRESS):
                if member is not None and member.active:
                    raise Refusal(409, "They are still a member, so they cannot be forgotten.", "forget_member")
                if member is not None and member.forgotten or member is None and not self.record.merged_away[member_id]:
                    return {}
                addresses = ([*addresses_of(member), *member.former_emails] if member
                             else self.record.merged_away[member_id])
                refusal = refusal_for(self.record, self._budget(places), None if member is None else member_id,
                                      addresses, self.server.organiser_email)
                if refusal is not None:
                    raise refusal
                forget(self.record, self.access, member_id, addresses)
            self.record.log.append({"at": write_time(places.now), "by": organiser.email,
                                    "action": "forgot a member", "member": FORMER_ADDRESS, "trip_id": None,
                                    "own": False, "refused": None})
            return {}

    def merge_member(self, caller: Caller, member_id: int, body: dict) -> dict:
        """The same person listed twice: `member_id` goes, `into` stays, and keeps all that was the double's."""
        with self._work() as places:
            organiser = self._organiser(places, caller)
            into = body.get("into")
            if isinstance(into, bool) or not isinstance(into, int):
                raise bad_request("Please give the number of the member who stays as `into`.", "into_bad")
            if into == member_id:
                raise bad_request("Please give a different member to merge into.", "into_bad")
            double, stay = self.record.member(member_id), self.record.member(into)
            if double is None or not double.active or stay is None or not stay.active:
                raise not_found("member")
            with self._refusal_logged(places, organiser, "merged a member into another", member=stay):
                if double.id == organiser.id:
                    raise Refusal(409, "You cannot merge yourself into someone else.", "merge_self")
                self._log(places, organiser, "merged a member into another", member=stay, newer=True)
                merge_members(places, self.access, double, stay)
            return {}

    def show_me(self, caller: Caller) -> dict:
        with self._work() as places:
            return _own_details(self._who(places, caller), places)

    def set_emergency(self, caller: Caller, member_id: int | None, body: dict) -> dict:
        """Set or replace an emergency contact: the caller's own (member_id None), or anyone's by an organiser."""
        with self._work() as places:
            asker = self._who(places, caller)
            member = self._emergency_owner(places, caller, member_id)
            contact = checks.emergency_contact(body)
            begun = self._begin(places)
            member.emergency = contact
            self._log_if_changed(places, begun, asker, "set a member's emergency contact", member=member)
            return {}

    def clear_emergency(self, caller: Caller, member_id: int | None) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member = self._emergency_owner(places, caller, member_id)
            begun = self._begin(places)
            member.emergency = None
            self._log_if_changed(places, begun, asker, "took away a member's emergency contact", member=member)
            return {}

    def _emergency_owner(self, places: TripPlaces, caller: Caller, member_id: int | None) -> Member:
        asker = self._who(places, caller)
        if member_id is None:
            return asker
        if not asker.organiser:
            raise organisers_only()
        member = self.record.member(member_id)
        if member is None or not member.active:
            raise not_found("member")
        return member

    def trip_emergency(self, caller: Caller, trip_id: int) -> dict:
        """Whom to ring for everyone going, for organisers only (not even the trip's leader)."""
        with self._work() as places:
            self._organiser(places, caller)
            trip = self._trip(trip_id)
            people = []
            for booking in trip.going:
                member = self.record.member(booking.member_id)
                people.append({"member_id": booking.member_id,
                               "name": member.shown_name if member else "Former member",
                               "guest_name": booking.guest_name,
                               "guests": [g.name for g in booking.guests],
                               "emergency": dict(member.emergency) if member and member.emergency else None})
            return {"people": people}

    def change_me(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            if ("timezone" not in body and "known_as" not in body and "second_email" not in body
                    and "own_copies" not in body):
                raise bad_request("Please give the time zone, or null for none.", "timezone_required")
            own_copies = body.get("own_copies", member.own_copies)
            if not isinstance(own_copies, bool):
                raise bad_request("Whether you want copies of what you do yourself must be true or false.",
                                  "own_copies_bad")
            zone = checks.time_zone(body, "timezone") if "timezone" in body else member.timezone
            known_as = checks.known_as(body) if "known_as" in body else member.known_as
            changes = {"second_email": body["second_email"]} if "second_email" in body else {}
            old_second = member.second_email
            if changes:
                change_details(self.record, member, changes)  # refuses before anything is changed
            member.timezone = zone
            member.known_as = known_as
            member.own_copies = own_copies
            self._drop_links_to_old_second(member, old_second)
            return _own_details(member, places)

    def set_away(self, caller: Caller, member_id: int | None, body: dict) -> dict:
        """Replace someone's times away: the caller's own (member_id None), or anyone's by an organiser."""
        with self._work() as places:
            asker = self._who(places, caller)
            member = self._emergency_owner(places, caller, member_id)
            away = read_away(body)
            begun = self._begin(places)
            member.away = away
            self._log_if_changed(places, begun, asker, "set a member's times away", member=member)
            return {"away": still_to_come(member, places.now, places.settings),
                    "going": self._going_while_away(places, member)}

    def _going_while_away(self, places: TripPlaces, member: Member) -> list[dict]:
        trips = [trip for trip in self.record.trips.values()
                 if trip.is_open(places.now) and trip.is_going(member.id) and is_away(trip, member, places.settings)]
        trips.sort(key=lambda trip: (trip.starts_at, trip.id))
        return [{"id": trip.id, "title": trip.title} for trip in trips]

    # ----- trips: organisers -----------------------------------------------------------------------

    def create_trip(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            return self._create_trips(places, organiser, body)

    def _create_trips(self, places: TripPlaces, organiser: Member, body: dict) -> dict:
        """Read the body and make the trip (or the series); nothing is made if anything in it is refused."""
        if True:
            title = self._title(body, required=True)
            starts_at = checks.time(body, "starts_at", "start time")
            total_places = checks.whole_number(body, "places", "number of places")
            kept = checks.places_kept(body) or 0
            _refuse_too_many_kept(kept, total_places)
            every_days, times = self._repeat(body)
            meeting_point = self._meeting_point(body) or ""
            grade = checks.grade(body) if "grade" in body else None
            distance = checks.distance_km(body) if "distance_km" in body else None
            reserve_limit = self._reserve_limit(body)
            lasts = read_days(body) if "days" in body else 1
            kit = read_kit(body) or []
            duties = read_duties(body) or []
            answers_by = read_answers_by(body) if "answers_by" in body else None
            deposit = read_deposit(body) if "deposit" in body else None
            budget = read_budget(body)
            deposit_by = read_deposit_by(body) if "deposit_by" in body else None
            opens_on = read_opens_on(body)
            needs = read_needs_at_least(body)
            needs_trips = read_needs_trips(body) if "needs_trips" in body else 0
            needs_trips_grade = read_needs_trips_grade(body)
            decide_by = read_decide_by(body)
            cancel_if_short = read_cancel_if_short(body) if "cancel_if_short" in body else False
            leader_extra = read_leader_extra(body) if "leader_extra" in body else False
            first_id = self.record.next_trip_id()
            trip_zone = checks.time_zone(body, "timezone") if "timezone" in body else None
            zone = ZoneInfo(trip_zone) if trip_zone else self.settings.zone
            trips = []
            for number in range(times):
                days = number * every_days
                trip = Trip(
                    id=first_id + number,
                    title=title,
                    starts_at=_same_clock_time(starts_at, days, zone),
                    places=total_places,
                    places_kept=kept,
                    created_by=organiser.id,
                    contacts=[organiser.id],
                    meeting_point=meeting_point,
                    grade=grade,
                    distance_km=distance,
                    reserve_limit=reserve_limit,
                    days=lasts,
                    timezone=trip_zone,
                    time_set_at=places.now.replace(microsecond=0),
                    series_id=first_id if times > 1 else None,
                )
                trip.kit = [replace(item, taken={}, returned={}, lost={}) for item in kit]
                trip.duties = [replace(duty, done_by=[]) for duty in duties]
                replace_questions(trip, read_questions(body, trip) or [])
                trip.answers_by = _days_on(answers_by, days)
                trip.deposit_pence = deposit
                trip.budget_pence = budget
                trip.deposit_by = _days_on(deposit_by, days)
                trip.opens_on = _days_on(opens_on, days)
                trip.needs_at_least = needs
                trip.needs_trips = needs_trips
                trip.needs_trips_grade = needs_trips_grade
                trip.decide_by = _days_on(decide_by, days)
                trip.cancel_if_short = cancel_if_short
                trip.leader_extra = leader_extra
                trips.append(trip)
            for trip in trips:  # nothing is made until every one has been read without a refusal
                self.record.trips[trip.id] = trip
                self._log(places, organiser, "created a trip", trip=trip)
            if "repeat" in body and body["repeat"] is not None:
                return {"id": first_id, "ids": [trip.id for trip in trips]}
            return {"id": first_id}

    def _repeat(self, body: dict) -> tuple[int, int]:
        """(every_days, times) from `repeat`; (0, 1) when there is none."""
        value = body.get("repeat")
        if value is None:
            return 0, 1
        message = ("Repeat must be like {\"every_days\": 7, \"times\": 4}: every_days a whole number "
                   "from 1 to 366, times a whole number from 2 to 52.")
        if not isinstance(value, dict) or set(value) != {"every_days", "times"}:
            raise bad_request(message, "repeat_bad")
        every, times = value["every_days"], value["times"]
        for number, low, high in ((every, 1, 366), (times, 2, 52)):
            if isinstance(number, bool) or not isinstance(number, int) or not low <= number <= high:
                raise bad_request(message, "repeat_bad")
        return every, times

    def copy_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """A new trip like an earlier one: nobody booked, not cancelled, at a new time.

        Its rooms and meals come too only when `with` asks for them.
        """
        with self._work() as places:
            organiser = self._organiser(places, caller)
            source = self._trip(trip_id)
            starts_at = checks.time(body, "starts_at", "start time")
            if starts_at <= places.now:
                raise bad_request("The start time must be in the future.", "starts_at_past")
            wanted = self._copy_with(body)
            take_dates = body.get("dates", True)
            if not isinstance(take_dates, bool):
                raise bad_request("Dates must be true or false.", "dates_bad")
            trip = Trip(
                id=self.record.next_trip_id(),
                title=source.title,
                starts_at=starts_at,
                places=source.places,
                created_by=organiser.id,
                contacts=list(source.contacts),
                meeting_point=source.meeting_point,
                grade=source.grade,
                distance_km=source.distance_km,
                reserve_limit=source.reserve_limit,
                days=source.days,
                timezone=source.timezone,
                time_set_at=places.now.replace(microsecond=0),
                needs_trips=source.needs_trips,
                needs_trips_grade=source.needs_trips_grade,
            )
            arranged = "arrangements" in wanted
            if arranged:
                trip.kit = [replace(item, taken={}, returned={}, lost={}) for item in source.kit]
                trip.duties = [replace(duty, done_by=[]) for duty in source.duties]
                trip.questions = deepcopy(source.questions)
                trip.next_question_id = source.next_question_id
                trip.deposit_pence = source.deposit_pence
                trip.budget_pence = source.budget_pence
                trip.needs_at_least = source.needs_at_least
                trip.cancel_if_short = source.cancel_if_short
                trip.leader_extra = source.leader_extra
            zone = self.settings.zone
            there = source.date_zone(zone)  # the copy has the source's time zone, if any
            shift = (starts_at.astimezone(there).date() - source.starts_at.astimezone(there).date()).days
            today = places.now.astimezone(zone).date()
            dates = {}
            for name in DATE_DETAILS:
                day = getattr(source, name)
                if day is None:
                    continue
                if not arranged:
                    continue
                moved = None
                if take_dates:
                    try:
                        moved = date.fromisoformat(day) + timedelta(days=shift)
                    except OverflowError:
                        moved = None
                    if moved is not None and moved < today:
                        moved = None
                setattr(trip, name, moved.isoformat() if moved else None)
                dates[name] = getattr(trip, name)
            self.record.trips[trip.id] = trip
            if "rooms" in wanted:
                self._copy_rooms(source, trip)
            if "meals" in wanted:
                self._copy_meals(source, trip)
            self._log(places, organiser, "copied a trip", trip=trip)
            return {"id": trip.id, "dates": dates, "left_out": self._left_out(source, trip)}

    @staticmethod
    def _left_out(source: Trip, trip: Trip) -> list[str]:
        """The arrangements set on the source that the copy does not have, in the stated order."""
        names = [("kit", bool(source.kit)), ("questions", bool(source.questions)),
                 ("deposit", source.deposit_pence is not None), ("places_kept", bool(source.places_kept)),
                 ("needs_at_least", source.needs_at_least is not None),
                 ("cancel_if_short", bool(source.cancel_if_short)), ("duties", bool(source.duties)),
                 ("budget", source.budget_pence is not None), ("leader_extra", bool(source.leader_extra))]
        left = [name for name, is_set in names if is_set]
        # places_kept is never carried along; the rest are there when the copy has them.
        have = {"kit": trip.kit, "questions": trip.questions, "deposit": trip.deposit_pence is not None,
                "needs_at_least": trip.needs_at_least is not None, "cancel_if_short": trip.cancel_if_short,
                "duties": trip.duties, "budget": trip.budget_pence is not None, "leader_extra": trip.leader_extra}
        left = [name for name in left if not have.get(name)]
        for name, key in (("opens_on", "opens_on"), ("answers_by", "answers_by"),
                          ("deposit_by", "deposit_by"), ("decide_by", "decide_by")):
            if getattr(source, key) is not None and getattr(trip, key) is None:
                left.append(name)
        return left

    def _copy_with(self, body: dict) -> list[str]:
        """What to copy besides the trip's details; nothing when `with` is left out."""
        if "with" not in body:
            return []
        wanted = body["with"]
        if not isinstance(wanted, list) or not wanted or any(item not in ("rooms", "meals", "arrangements") for item in wanted):
            raise bad_request('Say what to copy as a list holding "rooms", "meals" or "arrangements".', "with_bad")
        return wanted

    def _copy_rooms(self, source: Trip, trip: Trip) -> None:
        """The rooms only: who sleeps where belongs to the trip they were booked on."""
        if source.hut and source.hut.rooms:
            trip.hut = Hut(rooms=[replace(room) for room in source.hut.rooms])

    def _copy_meals(self, source: Trip, trip: Trip) -> None:
        """The menu only: no day, cook, shopper, skips or shopping. Ids count afresh on each trip."""
        plan = self.record.meal_plans.get(source.id)
        if not plan or not plan.meals:
            return
        # In the order the source lists them (by day), as the copies have no day to sort by.
        menu = sorted(plan.meals, key=lambda meal: (meal.date is None, meal.date or ""))
        meals = [replace(meal, id=number, ingredients=deepcopy(meal.ingredients), variants=deepcopy(meal.variants),
                         cook=None, shopper=None, skipped=[], date=None)
                 for number, meal in enumerate(menu, start=1)]
        self.record.meal_plans[trip.id] = TripMeals(meals, next_id=len(meals) + 1)

    def change_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            title = self._title(body, required=False)
            starts_at = checks.time(body, "starts_at", "start time", required=False)
            new_places = checks.whole_number(body, "places", "number of places", required=False)
            new_kept = checks.places_kept(body)
            _refuse_too_many_kept(trip.places_kept if new_kept is None else new_kept,
                                  trip.places if new_places is None else new_places)
            contacts = self._contacts(body)
            meeting_point = self._meeting_point(body)
            reserve_limit = self._reserve_limit(body)
            days = read_days(body) if "days" in body else trip.days
            grade = checks.grade(body) if "grade" in body else trip.grade
            distance = checks.distance_km(body) if "distance_km" in body else trip.distance_km
            questions = read_questions(body, trip)
            answers_by = read_answers_by(body) if "answers_by" in body else trip.answers_by
            deposit = read_deposit(body) if "deposit" in body else trip.deposit_pence
            budget = read_budget(body) if "budget" in body else trip.budget_pence
            deposit_by = read_deposit_by(body) if "deposit_by" in body else trip.deposit_by
            opens_on = read_opens_on(body) if "opens_on" in body else trip.opens_on
            needs = read_needs_at_least(body) if "needs_at_least" in body else trip.needs_at_least
            needs_trips = read_needs_trips(body) if "needs_trips" in body else trip.needs_trips
            needs_trips_grade = (read_needs_trips_grade(body) if "needs_trips_grade" in body
                                 else trip.needs_trips_grade)
            decide_by = read_decide_by(body) if "decide_by" in body else trip.decide_by
            cancel_if_short = read_cancel_if_short(body) if "cancel_if_short" in body else trip.cancel_if_short
            leader_extra = read_leader_extra(body) if "leader_extra" in body else trip.leader_extra
            new_zone = checks.time_zone(body, "timezone") if "timezone" in body else trip.timezone
            kit = read_kit(body)
            duties = read_duties(body)
            if kit is not None:
                replace_kit(trip, kit)  # refuses before anything below changes
            if duties is not None:
                replace_duties(trip, duties, places.notices)
            details_changed = (title is not None and title != trip.title) or (
                starts_at is not None and starts_at != trip.starts_at)
            if starts_at is not None and starts_at != trip.starts_at:
                trip.time_set_at = places.now.replace(microsecond=0)
                for car in trip.cars:
                    car.leaves_at += starts_at - trip.starts_at
            trip.title = title if title is not None else trip.title
            trip.starts_at = starts_at or trip.starts_at
            trip.timezone = new_zone
            trip.contacts = contacts if contacts is not None else trip.contacts
            trip.meeting_point = meeting_point if meeting_point is not None else trip.meeting_point
            trip.grade = grade
            trip.days = days
            trip.distance_km = distance
            if questions is not None:
                replace_questions(trip, questions)
            trip.answers_by = answers_by
            trip.deposit_pence = deposit
            trip.budget_pence = budget
            if deposit_by != trip.deposit_by:  # another day starts afresh
                trip.deposit_told = []
            trip.deposit_by = deposit_by
            trip.opens_on = opens_on
            trip.needs_at_least = needs
            trip.needs_trips = needs_trips
            trip.needs_trips_grade = needs_trips_grade
            if decide_by != trip.decide_by:  # another day starts afresh
                trip.headcount_decided = False
            trip.decide_by = decide_by
            trip.cancel_if_short = cancel_if_short
            trip.leader_extra = leader_extra
            if "reserve_limit" in body:  # null takes the limit away; people already waiting stay
                trip.reserve_limit = reserve_limit
            if details_changed:
                self._tell_everyone_booked(places, trip, tell.CHANGED)
            if new_kept is not None:
                trip.places_kept = new_kept
            if new_places is not None:
                places.change_places(trip, new_places)
            places.fill_free_places(trip)
            self._log(places, organiser, "changed a trip", trip=trip)
            return {}

    def cancel_trip(self, caller: Caller, trip_id: int, body: dict | None = None) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            rest = False
            if body and "series" in body:
                if body["series"] != "rest":
                    raise bad_request('The series can only be "rest", to cancel this trip and the later ones.',
                                      "series_bad")
                rest = True
            doomed = [trip]
            if rest and trip.series_id is not None:
                mark = (trip.starts_at, trip.id)
                later = [other for other in self.record.trips.values()
                         if other.series_id == trip.series_id and (other.starts_at, other.id) > mark
                         and not other.has_started(places.now)]
                doomed += sorted(later, key=lambda other: (other.starts_at, other.id))
            for one in doomed:
                if not one.cancelled:
                    places.cancel(one)
                    self._log(places, organiser, "cancelled a trip", trip=one)
            return {}

    def delete_trip(self, caller: Caller, trip_id: int) -> dict:
        """Take away for good a trip made by mistake: see deleting.py."""
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            with self._refusal_logged(places, organiser, "deleted a trip", trip=trip):
                refusal = refusal_to_delete(self.record, trip, places.now)
                if refusal is not None:
                    raise refusal
            delete_trip(self.record, trip, organiser, places)
            self._log(places, organiser, "deleted a trip", trip=trip, newer=True)
            return {}

    def deleted_trips(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return {"trips": [dict(item) for item in reversed(self.record.deleted_trips)]}

    def restore_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if trip.cancelled:
                places.restore(trip)
                self._log(places, organiser, "restored a trip", trip=trip)
            return {}

    def close_signups(self, caller: Caller, trip_id: int, body: dict | None) -> dict:
        return self._hand_signups(caller, trip_id, body, True)

    def open_signups(self, caller: Caller, trip_id: int, body: dict | None) -> dict:
        return self._hand_signups(caller, trip_id, body, False)

    def _hand_signups(self, caller: Caller, trip_id: int, body: dict | None, closing: bool) -> dict:
        """An organiser or the trip's leader shuts or opens sign-ups by hand."""
        with self._work() as places:
            who = self._who(places, caller)
            trip = self.record.trips.get(trip_id)
            if not who.organiser and (trip is None or trip.leader_id != who.id):
                raise organisers_only()
            if trip is None:
                raise not_found("trip")
            reason = None
            if closing:
                body = body if isinstance(body, dict) else {}
                value = body.get("reason")
                if value is not None:
                    if not isinstance(value, str):
                        raise bad_request("The reason must be written as text, or null for none.", "reason_bad")
                    value = value.strip()
                    if not 1 <= len(value) <= 200 or len(value.splitlines()) != 1:
                        raise bad_request("The reason must be one line of 1 to 200 characters, or null for none.",
                                          "reason_bad")
                    reason = value
            before = (trip.signups_closed, trip.closed_reason)
            places.set_signups_closed(trip, closing, reason)
            if before != (trip.signups_closed, trip.closed_reason):
                self._log(places, who, "closed a trip's sign-ups" if closing else "opened a trip's sign-ups",
                          trip=trip)
            return {}

    def waiting_list(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            rows = []
            for booking in trip.waiting:
                member = self.record.members[booking.member_id]
                rows.append({"member_id": member.id, "name": member.name_seen_by(organiser),
                             "guest_name": booking.guest_name,
                             "guests": [g.name for g in booking.guests],
                             "since": write_time(booking.since) if booking.since else None,
                             "offered": places.may_accept(trip, member.id),
                             "away": is_away(trip, member, places.settings)})
            return {"waiting": rows}

    def put_waiting_in_order(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            wanted = body.get("member_ids", checks.MISSING)
            if (not isinstance(wanted, list)
                    or any(isinstance(item, bool) or not isinstance(item, int) for item in wanted)):
                raise bad_request("Please give member_ids as a list of member numbers.", "member_ids_bad")
            with self._refusal_logged(places, organiser, "put a trip's waiting list in order", trip=trip):
                places.put_in_order(trip, wanted)
            self._log(places, organiser, "put a trip's waiting list in order", trip=trip, newer=True)
            return {}

    def _title(self, body: dict, required: bool) -> str | None:
        title = checks.text(body, "title", "trip title", required)
        if title is not None and not title:
            raise bad_request("Please give the trip a title.", "title_required")
        return title

    def _meeting_point(self, body: dict) -> str | None:
        return checks.one_line(body, "meeting_point", "meeting point", 200)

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

    def list_trips(self, caller: Caller, include_past: bool, grades: list[str] | None = None,
                   series: list[str] | None = None, for_me: bool = False,
                   query: dict | None = None) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            if grades is not None and (len(grades) != 1 or grades[0] not in checks.GRADES):
                raise bad_request("The grade must be easy, moderate or hard.", "grade_bad")
            series_id = None
            if series is not None:
                if len(series) != 1 or not re.fullmatch(r"[0-9]+", series[0]):
                    raise bad_request("The series must be the number of a trip.", "series_bad")
                series_id = int(series[0])
            find = _Finding.read(query or {}, self.record)
            zone = member_zone(viewer.timezone, places.settings.zone)
            trips = [trip for trip in self.record.trips.values()
                     if (include_past or not trip.has_started(places.now))
                     and find.accepts(trip, viewer, zone, places)
                     and (grades is None or trip.grade in grades)
                     and (series_id is None or trip.series_id == series_id)
                     and not (for_me and trip.booking_of(viewer.id) is None
                              and walks_missing(self.record, trip, viewer.id, places.now) > 0)
                     and not (for_me and trip.booking_of(viewer.id) is None
                              and is_away(trip, viewer, places.settings))]
            trips.sort(key=lambda trip: (trip.starts_at, trip.id))
            reply = {}
            if find.after is not None:
                mark = (find.after.starts_at, find.after.id)
                trips = [trip for trip in trips if (trip.starts_at, trip.id) > mark]
            if find.limit is not None:
                reply["more"] = len(trips) > find.limit
                trips = trips[:find.limit]
            return {"trips": [trip_summary(trip, viewer, places) for trip in trips], **reply}

    def my_trips(self, caller: Caller, wanted_date: Callable[[], date | None]) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            day = wanted_date()  # read after `_who`, so that nobody is told to log in first
            trips = [trip for trip in self.record.trips.values()
                     if trip.is_open(places.now) and trip.booking_of(viewer.id)]
            trips.sort(key=lambda trip: (trip.starts_at, trip.id))
            entries = [my_trip(trip, viewer, places) for trip in trips]
            if day is not None:
                entries = [entry for entry in entries if entry["date"] <= day.isoformat() <= entry["last_day"]]
            return {"trips": entries}

    def my_history(self, caller: Caller, wanted_year: Callable[[], str | None]) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            year = wanted_year()  # read after `_who`, so that nobody is told to log in first
            return self._history(places, viewer, viewer, year)

    def member_history(self, caller: Caller, member_id: int, wanted_year: Callable[[], str | None]) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None or not member.active:
                raise not_found("member")
            year = wanted_year()
            return self._history(places, member, organiser, year)

    def _history(self, places: TripPlaces, member: Member, reader: Member, year: str | None) -> dict:
        """The trips that had started, uncancelled, with the member going; latest first."""
        trips = [trip for trip in self.record.trips.values()
                 if not trip.cancelled and trip.has_started(places.now) and trip.is_going(member.id)]
        trips.sort(key=lambda trip: (trip.starts_at, trip.id), reverse=True)
        entries = [history_entry(trip, member, reader, places) for trip in trips]
        if year is not None:
            entries = [entry for entry in entries if entry["date"][:4] == year]
        counted = [entry for entry in entries if entry["present"] is not False]
        total = round(sum(entry["distance_km"] or 0 for entry in counted), 1)
        return {"trips": entries, "count": len(counted), "distance_km": total or 0}

    def show_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            return trip_in_full(trip, viewer, places)

    def trip_sheet(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            reader = self._who(places, caller)
            if reader.organiser:
                trip = self._trip(trip_id)
            else:  # the trip's leader may read it too
                trip = self.record.trips.get(trip_id)
                if trip is None or trip.leader_id != reader.id:
                    raise organisers_only()
            return {"text": self.post.trip_sheet_text(self.record, trip, reader)}

    def joining_note(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            reader = self._who(places, caller)
            trip = self._trip(trip_id)
            if not trip.is_going(reader.id):
                raise Refusal(403, "Only someone going on this trip has a joining note for it.", "not_on_trip")
            return {"text": self.post.joining_note_text(self.record, trip, reader)}

    def missing_list(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            reader = self._who(places, caller)
            trip = self._trip(trip_id)
            record, now, settings = places.record, places.now, places.settings
            if reader.organiser:
                people = []
                for booking in trip.going:
                    words = words_missing(record, settings, trip, booking.member_id, now)
                    if words:
                        member = record.member(booking.member_id)
                        people.append({"member_id": booking.member_id,
                                       "name": member.shown_name if member else "Former member", "missing": words})
                return {"people": people}
            if not trip.is_going(reader.id):
                raise Refusal(403, "Only someone going on this trip can see what is missing for it.", "not_on_trip")
            return {"missing": words_missing(record, settings, trip, reader.id, now)}

    def ask_missing(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            who = self._who(places, caller)
            trip = self._trip(trip_id)
            if not who.organiser and trip.leader_id != who.id:
                raise Refusal(403, "Only an organiser or the trip's leader can ask for what is missing.",
                              "organisers_or_leader_only")
            if not trip.is_open(places.now):
                raise Refusal(409, "This trip is cancelled or has started, so nobody can be asked now.", "trip_closed")
            asked = ask_by_hand(trip, places.record, places.settings, places.now, places.notices,
                               None if who.own_copies else who.id)
            return {"asked": asked}

    def name_leader(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            wanted = body.get("member_id", checks.MISSING)
            if wanted is checks.MISSING or (wanted is not None and (isinstance(wanted, bool) or not isinstance(wanted, int))):
                raise bad_request("Please give the leader's member number, or null for no leader.", "member_id_bad")
            named = self.record.member(wanted if wanted is not None else trip.leader_id)
            with self._refusal_logged(places, organiser, "cleared a trip's leader" if wanted is None
                                      else "named a trip's leader", member=named, trip=trip):
                if not trip.is_open(places.now):
                    raise Refusal(409, "This trip is cancelled or has started, so its leader cannot change.",
                                  "trip_closed")
                if wanted is not None and not trip.is_going(wanted):
                    raise Refusal(409, "The leader must be someone going on the trip.", "leader_not_going")
            if wanted == trip.leader_id:
                return {}
            before = self.record.member(trip.leader_id) if trip.leader_id is not None else None
            trip.leader_id = wanted
            places.fill_free_places(trip)  # one go: the new leader's place is freed, the old one's taken
            if wanted is None:
                self._log(places, organiser, "cleared a trip's leader", member=before, trip=trip, newer=True)
            else:
                leader = self.record.member(wanted)
                if wanted != organiser.id:
                    places.notices.append(Notice(tell.LEADER_NAMED, wanted, trip.id))
                self._log(places, organiser, "named a trip's leader", member=leader, trip=trip, newer=True)
            return {}

    # ----- messages to the people on a trip -----------------------------------------------------------

    MESSAGE_TARGETS = ("going", "waiting", "everyone")
    MESSAGE_LONGEST = 2000

    def send_message(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            sender = self._who(places, caller)
            trip = self._trip(trip_id)
            leads = trip.leader_id == sender.id and trip.is_going(sender.id)
            if not (sender.organiser or leads):
                raise Refusal(403, "Only an organiser or the trip's leader can write to the trip.", "message_not_allowed")
            text = checks.text(body, "text", "message")
            if not text or len(text) > self.MESSAGE_LONGEST:
                raise bad_request(f"The message must be 1 to {self.MESSAGE_LONGEST} characters.", "text_bad")
            target = body.get("to", "going") if "to" in body else "going"
            if target not in self.MESSAGE_TARGETS or not isinstance(target, str):
                raise bad_request("Say who the message is for: going, waiting or everyone.", "to_bad")
            if not sender.organiser and target != "going":
                raise Refusal(403, "The leader can only write to those going.", "message_not_allowed")
            message = TripMessage(max((m.id for m in trip.messages), default=0) + 1,
                                  places.now.replace(microsecond=0), sender.id, target, text)
            begun = self._begin(places)
            trip.messages.append(message)
            readers = (trip.going if target in ("going", "everyone") else []) + (
                trip.waiting if target in ("waiting", "everyone") else [])
            for booking in readers:
                member = self.record.member(booking.member_id)
                if member is not None and member.active:
                    places.notices.append(Notice(tell.MESSAGE, member.id, trip.id,
                                                 {"text": text, "sender_id": sender.id}, by=sender.id))
            self._log_if_changed(places, begun, sender, "sent a message to a trip", trip=trip)
            return {"id": message.id}

    def read_messages(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            reader = self._who(places, caller)
            trip = self._trip(trip_id)
            if reader.organiser:
                seen = ("going", "waiting", "everyone")
            elif trip.is_going(reader.id):
                seen = ("going", "everyone")
            elif trip.waiting_position(reader.id) is not None:
                seen = ("waiting", "everyone")
            else:
                raise Refusal(403, "Only an organiser or someone booked on the trip can read its messages.",
                              "messages_not_allowed")
            out = []
            for message in sorted(trip.messages, key=lambda m: (m.at, m.id)):
                if message.to in seen:
                    sender = self.record.member(message.from_id)
                    out.append({"id": message.id, "at": write_time(message.at),
                                "from_name": sender.name_seen_by(reader) if sender else "Former member",
                                "to": message.to, "text": message.text})
            return {"messages": out}

    def _signup_values(self, body: dict) -> tuple[str | None, str | None, list[str] | None, bool | None]:
        """What a sign-up says about a guest and a bed; left out or null means as it was."""
        guest_name = checks.text(body, "guest_name", "guest's name", required=False) or None
        guests = self._guests_asked_for(body, guest_name)
        guest_diet = guest_allergies = None
        if body.get("guest_diet") is not None:
            guest_diet = meal_input.diet(body, "guest_diet", self.settings.meals)
        if body.get("guest_allergies") is not None:
            guest_allergies = meal_input.words(body["guest_allergies"], "guest's allergies")
        bed = body.get("bed")
        if bed is not None and not isinstance(bed, bool):
            raise bad_request("Bed must be true or false.", "bed_bad")
        return guest_name, guest_diet, guest_allergies, bed, guests

    def _guests_asked_for(self, body: dict, guest_name: str | None) -> list[dict] | None:
        """`guests` as a list of {"name", "diet", "allergies"} (the last two None when not said); None if not given."""
        if body.get("guests") is None:
            return None
        raw = body["guests"]
        if guest_name:
            raise bad_request("Please give either guest_name or guests, not both.", "guests_both")
        if not isinstance(raw, list) or any(not isinstance(item, dict) for item in raw):
            raise bad_request("Guests must be a list of objects with a name, diet and allergies.", "guests_bad")
        limit = self.settings.guest_limit
        if raw and limit < 1:
            raise bad_request("This club does not take guests on its trips.", "guests_not_allowed")
        if len(raw) > limit:
            raise bad_request(f"A booking may have at most {limit} guest{'s' if limit != 1 else ''} on this "
                              "club's trips.", "too_many_guests")
        found: list[dict] = []
        for item in raw:
            name = checks.text(item, "name", "guest's name")
            if not name:
                raise bad_request("Please give the guest's name.", "name_required")
            if any(same_name(name, other["name"]) for other in found):
                raise bad_request(f"{name.strip()} is in the list of guests twice.", "guests_repeated")
            diet = allergies = None
            if item.get("diet") is not None:
                diet = meal_input.diet(item, "diet", self.settings.meals)
            if item.get("allergies") is not None:
                allergies = meal_input.words(item["allergies"], "guest's allergies")
            found.append({"name": name.strip(), "diet": diet, "allergies": allergies})
        return found

    def sign_up_group(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """An organiser signs up up to 30 members in one call, in the order of the list."""
        with self._work() as places:
            asker = self._organiser(places, caller)
            people = body.get("people")
            if not isinstance(people, list) or not 1 <= len(people) <= MOST_SIGNED_UP_AT_ONCE:
                raise bad_request(f"Please give `people` as a list of 1 to {MOST_SIGNED_UP_AT_ONCE} members.",
                                  "people_bad")
            flags = {}
            for key in ("all_or_none", "together"):
                flags[key] = body.get(key, False)
                if not isinstance(flags[key], bool):
                    raise bad_request(f"{key} must be true or false.", f"{key}_bad")
            entries: list[tuple[Member, tuple]] = []
            seen: set[int] = set()
            for item in people:
                if not isinstance(item, dict):
                    raise bad_request("Each of the people must be an object with a `member_id`.", "people_bad")
                member_id = item.get("member_id")
                if isinstance(member_id, bool) or not isinstance(member_id, int):
                    raise bad_request("Each of the people must be given by their member number.", "member_id_bad")
                member = self.record.member(member_id)
                if member is None or not member.active:
                    raise bad_request(f"There is no member with the number {member_id}.", "member_id_bad")
                if member_id in seen:
                    raise bad_request(f"Member {member_id} is in the list twice.", "people_repeated")
                seen.add(member_id)
                values = self._signup_values(item)
                if (values[0] or values[4]) and self.settings.guest_limit < 1:
                    raise bad_request("This club does not take guests on its trips.", "guests_not_allowed")
                entries.append((member, values))
            trip = self._trip(trip_id)
            with self._refusal_logged(places, asker, "signed up a member", trip=trip):
                self._group_checked(places, trip, asker, entries, flags)
            begun = {member.id: trip.booking_of(member.id) is not None for member, _ in entries}
            outcomes = self._deal_with(places, trip, asker, entries)
            results = []
            booked = []
            for (member, _), (status, message) in zip(entries, outcomes):
                if status == "refused":
                    results.append({"member_id": member.id, "status": "refused", "message": message})
                    continue
                if trip.booking_of(member.id) is not None:
                    booked.append(member.id)
                if not begun[member.id]:
                    self._log(places, asker, "signed up a member", member=member, trip=trip, newer=True)
                reply = places.booking_reply(trip, member.id)
                results.append({"member_id": member.id, **reply})
            if flags["together"] and len(booked) >= 2:
                join_together(trip, booked)
            return {"results": results}

    def _group_checked(self, places: TripPlaces, trip: Trip, asker: Member, entries: list, flags: dict) -> None:
        """Refuse a whole group with 409 when the trip is shut to it, or not all can go and all must."""
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can join it.", "trip_cancelled")
        if trip.has_started(places.now):
            raise Refusal(409, "This trip has already started, so it is too late to sign up.", "trip_started")
        if flags["all_or_none"]:
            trial = TripPlaces(deepcopy(self.record), self.settings, places.now, [])
            outcomes = self._deal_with(trial, trial.record.trips[trip.id], asker, entries)
            for (member, _), (status, _message) in zip(entries, outcomes):
                if status in ("waiting", "refused"):
                    raise Refusal(409, f"Nobody was signed up, because {member.shown_name} "
                                       f"{'would have to wait' if status == 'waiting' else 'would be refused'}.",
                                  "group_not_all_going")

    def _deal_with(self, places: TripPlaces, trip: Trip, asker: Member, entries: list) -> list[tuple[str, str | None]]:
        """Sign each one up in turn as an organiser would; (status, message) for each, in order."""
        outcomes = []
        for member, (guest_name, guest_diet, guest_allergies, bed, guests) in entries:
            if trip.booking_of(member.id) is not None:
                outcomes.append(("booked", None))
                continue
            try:
                places.sign_up(trip, member, guest_name, member.id != asker.id, guest_diet, guest_allergies, bed,
                               False, True, guests)
            except Refusal as refusal:
                outcomes.append(("refused", refusal.message))
                continue
            outcomes.append(("going" if trip.is_going(member.id) else "waiting", None))
        # the ones who were already booked, or who got a place, may have moved since; answered by the caller
        return outcomes

    def sign_up(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            guest_name, guest_diet, guest_allergies, bed, guests = self._signup_values(body)
            use_kept = False
            if "use_kept" in body:
                if not asker.organiser:
                    raise organisers_only()
                use_kept = body["use_kept"]
                if not isinstance(use_kept, bool):
                    raise bad_request("Use kept must be true or false.", "use_kept_bad")
            trip = self._trip(trip_id)
            reply = places.sign_up(trip, member, guest_name, for_someone_else, guest_diet, guest_allergies, bed,
                                   use_kept, asker.organiser, guests)
            if for_someone_else:
                self._log(places, asker, "signed up a member", member=member, trip=trip)
            return reply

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

    def remove_guest(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """Take a guest off a booking; the member keeps their place."""
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            trip = self._trip(trip_id)
            name = checks.text(body, "name", "guest's name", required=False)
            if name is not None and not name:
                raise bad_request("Please give the guest's name.", "name_required")
            begun = self._begin(places)
            with self._refusal_logged(places, asker, "took a member's guest off", member=member, trip=trip):
                reply = places.remove_guest(trip, member, for_someone_else, name)
            self._log_if_changed(places, begun, asker, "took a member's guest off", member=member, trip=trip)
            return reply

    def transfer(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """Change a booking from one trip to another, in one go."""
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            to = body.get("to")
            if isinstance(to, bool) or not isinstance(to, int):
                raise bad_request("Please give the number of the trip to change to as `to`.", "to_bad")
            trip = self._trip(trip_id)
            if to == trip.id:
                raise bad_request("Please give a different trip to change to.", "to_bad")
            other = self._trip(to)
            booking = trip.booking_of(member.id)
            ahead = [b.member_id for b in trip.going[:trip.going.index(booking)]] if booking in trip.going else []
            late = trip.is_going(member.id) and places.in_late_window(trip)
            heads = booking.seats if booking else 1
            begun = self._begin(places)
            with self._refusal_logged(places, asker, "changed a member to another trip", member=member, trip=trip):
                reply = places.transfer(trip, other, member, for_someone_else, asker.organiser)
                if late:
                    self._budget(places).note_late_drop(trip, member.id, heads, ahead)
                self._carry_deposit(trip, other, member.id)
            places.notices.append(Notice(tell.TRANSFERRED, member.id, trip.id,
                                         {"other_title": other.title, "other_time": other.starts_at, "other_id": other.id,
                                          "standing": _standing_words(reply),
                                          **({} if for_someone_else else {"doer": "You have", "yourself": "yourself"})},
                                         by=asker.id))
            self._log_if_changed(places, begun, asker, "changed a member to another trip", member=member, trip=trip)
            return reply

    def _carry_deposit(self, trip: Trip, other: Trip, member_id: int) -> None:
        """A deposit recorded on the old trip goes to the new one, unless one is there already."""
        here = self.record.ledgers.get(trip.id)
        if here is None or member_id not in here.deposits:
            return
        there = self.record.ledgers.get(other.id)
        if there is None:
            there = Ledger()
        if here.settled is not None or there.settled is not None or member_id in there.deposits:
            return
        there.deposits[member_id] = here.deposits.pop(member_id)
        self.record.ledgers[other.id] = there

    def watch_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """Ask to be told when sign-ups open (`{}` or `{"watch": true}`), or stop asking (`{"watch": false}`)."""
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            wanted = body.get("watch", True)
            if not isinstance(wanted, bool):
                raise bad_request("Watch must be true or false.", "watch_bad")
            begun = self._begin(places)
            with self._refusal_logged(places, member, "asked to be told when a trip opens" if wanted
                                      else "stopped asking to be told when a trip opens", member=member, trip=trip):
                reply = watch(places, trip, member, wanted)
            self._log_if_changed(places, begun, member, "asked to be told when a trip opens" if wanted
                                 else "stopped asking to be told when a trip opens", member=member, trip=trip)
            return reply

    def accept(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            return places.accept(self._trip(trip_id), member)

    def give_place(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """Offer the caller's own place to another member by email address; `{"to": null}` takes it back."""
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            if "to" not in body:
                raise bad_request("Please give the email address to offer your place to as `to`, "
                                  "or null to take the offer back.", "to_bad")
            return places.give(trip, member, body["to"])

    def take_place(self, caller: Caller, trip_id: int) -> dict:
        """Take the place on offer to the caller, in the giver's stead and at the giver's place in the order."""
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            places.tidy_gives(trip)
            offer = next((give for give in trip.gives if give.to == member.id), None)
            with self._refusal_logged(places, member, "took over a place", member=member, trip=trip):
                reply = places.take(trip, member)
            self._pass_on_costs(trip, offer.giver, member.id)
            return reply

    def _pass_on_costs(self, trip: Trip, giver_id: int, taker_id: int) -> None:
        """The giver is not a late drop-out; whoever dropped late after the giver's place keeps their spot."""
        ledger = self.record.ledgers.get(trip.id)
        if ledger is None:
            return
        ledger.late_drops = [drop for drop in ledger.late_drops if drop["member_id"] != giver_id]
        for drop in ledger.late_drops:
            if giver_id in drop.get("ahead", []):
                drop["ahead"] = list(dict.fromkeys(taker_id if m == giver_id else m for m in drop["ahead"]))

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
            record = self.record.to_dict()
            return {"exported_at": write_time(places.now), **record}

    def stats(self, caller: Caller) -> dict:
        """A few numbers for the committee; upcoming means not started and not cancelled."""
        with self._work() as places:
            self._organiser(places, caller)
            upcoming = [trip for trip in self.record.trips.values() if trip.is_open(places.now)]
            return {
                "members": sum(member.active for member in self.record.members.values()),
                "upcoming_trips": len(upcoming),
                "places": sum(trip.places for trip in upcoming),
                "places_taken": sum(trip.places_taken() for trip in upcoming),
                "waiting": sum(len(trip.waiting) for trip in upcoming),
                "no_shows": sum(register_counts(trip)[1] for trip in self.record.trips.values()
                                if trip.has_started(places.now) and not trip.cancelled),
            }

    def rates(self, caller: Caller) -> dict:
        """The club's exchange rates, for anyone logged in."""
        with self._work() as places:
            self._who(places, caller)
            return {"rates": dict(self.settings.exchange_rates)}

    def read_log(self, caller: Caller, query: dict | None = None) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            trip_id = _trip_filter(query or {})
            refused = _one_value(query or {}, "refused")
            if refused not in (None, "0", "1"):
                raise bad_request("refused can only be 1 or 0.", "refused_bad")
            return {"log": [{**entry, "own": bool(entry.get("own", False)), "refused": entry.get("refused")}
                            for entry in self.record.log
                            if (trip_id is None or entry.get("trip_id") == trip_id)
                            and (refused is None or (entry.get("refused") is not None) == (refused == "1"))]}

    def mail_failures(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return {"failures": list(self.record.mail_failures)}

    def _log(self, places: TripPlaces, by: Member, action: str, member: Member | None = None,
             trip: Trip | None = None, newer: bool = False, refused: str | None = None,
             member_email: str | None = None) -> None:
        """what somebody did, to whom and when. `newer`: a call from Change 31 on, where `own` can be true.

        `refused`: the message the caller was given, when the call was refused (Change 79).
        `member_email` names the one it was done to when that is not a member on record."""
        self.record.log.append({
            "at": write_time(places.now),
            "by": by.email,
            "action": action,
            "member": member.email if member else member_email,
            "trip_id": trip.id if trip else None,
            "own": bool(newer and member is not None and member.id == by.id),
            "refused": refused,
        })

    @contextmanager
    def _refusal_logged(self, places: TripPlaces, by: Member, action: str, member: Member | None = None,
                        trip: Trip | None = None, member_email: str | None = None) -> Iterator[None]:
        """A call of Change 31 or later that is refused with 409 leaves the entry it would have made.

        Wrap the part of the call that can be refused for that reason; the refusal goes on to the caller."""
        try:
            yield
        except Refusal as refusal:
            if refusal.status == 409:
                self._log(places, by, action, member=member, trip=trip, newer=True, refused=refusal.message,
                          member_email=member_email)
            raise

    def _begin(self, places: TripPlaces) -> tuple[str, int]:
        """Note how things stand, to see afterwards whether a call changed anything or sent a mail."""
        state = self.record.to_dict()
        state.pop("log")
        return json.dumps(state, sort_keys=True), len(places.notices)

    def _log_if_changed(self, places: TripPlaces, begun: tuple[str, int], by: Member, action: str,
                        member: Member | None = None, trip: Trip | None = None) -> None:
        """One entry for a call of Change 31 or later, if it changed something or sent a mail."""
        now = self._begin(places)
        if now != begun:
            self._log(places, by, action, member=member, trip=trip, newer=True)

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

    def list_costs(self, caller: Caller, trip_id: int, query: dict) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            return self._budget(places).list_costs(self._trip(trip_id), viewer, query.get("category"))

    def read_cost_log(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return self._budget(places).change_record(self._trip(trip_id))

    def club_fund(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            return self._budget(places).club_fund(self._trip(trip_id), organiser, body)

    def settlement(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            return self._budget(places).settlement(self._trip(trip_id), viewer)

    def mark_paid(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            by = self._who(places, caller)
            trip = self._trip(trip_id)
            payer = self._budget(places).mark_paid(trip, by, body)
            if payer is not None and payer != by.id:
                self._log(places, by, "marked a payment as paid", member=self.record.member(payer), trip=trip)
            return {}

    def settle_costs(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if self._budget(places).settle(trip, body):
                self._log(places, organiser, "settled the costs of a trip", trip=trip)
            return {}

    def year_accounts(self, caller: Caller, wanted_year: Callable[[], str | None]) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            year = wanted_year()  # read after the organiser check, so that members are told 403 first
            if year is None:
                year = f"{places.now.astimezone(self.settings.zone).year:04d}"
            return accounts.year_accounts(self._budget(places), year)

    def leaders(self, caller: Caller, wanted_year: Callable[[], str | None]) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            year = wanted_year()  # read after the organiser check, so that members are told 403 first
            if year is None:
                year = f"{places.now.astimezone(self.settings.zone).year:04d}"
            return leaders_report(self.record, self.settings, places.now, year)

    def my_leading(self, caller: Caller, wanted_year: Callable[[], str | None]) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            year = wanted_year()
            return my_leading(self.record, self.settings, places.now, viewer, year)

    def my_accounts(self, caller: Caller) -> dict:
        with self._work() as places:
            return accounts.my_accounts(self._budget(places), self._who(places, caller))

    def reopen_costs(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if self._budget(places).reopen(trip):
                self._log(places, organiser, "reopened the costs of a trip", trip=trip)
            return {}
