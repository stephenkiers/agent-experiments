"""The club office: the one door every request and every tick of the clock goes through.

Each piece of work happens under one lock: read the clock, apply the club's rules, do anything
that has fallen due, save to disk, and only then post the mail. The web layer calls these methods
and never touches the records itself.
"""

from __future__ import annotations

import copy
import json
import threading
import time as wall_clock
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Iterator

from . import checks
from . import board, leaders, missing, deposit_watch, duties, enough, feedback, gifts, history, joining_note, kit_back, kit_desk, questions, register
from . import notices as tell
from .access import AccessRecord, Doorkeeper
from .cabins import hut_of, settle_all
from .budget import TripBudget
from .cabin_records import Hut, Room
from .meal_records import Meal, TripMeals
from zoneinfo import ZoneInfo

from .clock import Clock, last_day, local_date, local_start, trip_date, write_time
from .membership import (active_organiser, add_member, addresses_for_mail, find_member_by_address, refuse_address_if_taken,
                         same_address)
from .notices import Notice
from .places import TripPlaces
from .post import Post
from .records import ClubRecord, Member, Trip
from .money import BadAmount, parse_amount
from .refusals import Refusal, bad_request, not_found, organisers_only
from .settings import ClubSettings, ServerSettings
from .settling import load_rules
from .storage import Storage
from . import finding, forgetting, mailbox, merge
from .timed_work import do_what_is_due, skip_sheet_if_late
from .trip_sheet import sheet_text
from .views import name_for, trip_in_full, trip_summary



class Caller:
    """Who a request says it comes from: a session, or an address header."""

    def __init__(self, bearer: str | None, header_email: str | None):
        self.bearer = bearer
        self.header_email = header_email


def _same_clock_time(first, shift: timedelta, zone):
    """The first start moved on by `shift`, at the same time by the clock in the club's zone."""
    if not shift:
        return first
    local = first.astimezone(zone)
    return (local.replace(tzinfo=None) + shift).replace(tzinfo=zone).astimezone(first.tzinfo)


# Trip details that are dates; a copy takes them over, moved as far as the copy is from the original.
ARRANGEMENTS = ("kit", "questions", "deposit", "places_kept", "needs_at_least", "cancel_if_short", "duties",
                "budget", "leader_extra")
COPIED_DATES = ("opens_on", "answers_by", "deposit_by", "decide_by")


def _moved(day: str | None, shift: timedelta) -> str | None:
    """A date YYYY-MM-DD moved on by the shift."""
    if day is None or not shift:
        return day
    return (datetime.strptime(day, "%Y-%m-%d").date() + shift).isoformat()


def _is_set(trip: Trip, name: str) -> bool:
    """Whether an arrangement of the trip is something that somebody set."""
    if name == "deposit":
        return trip.deposit_pence is not None
    if name == "budget":
        return trip.budget_pence is not None
    value = getattr(trip, name)
    if name == "needs_at_least":
        return value is not None
    return bool(value)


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
            mailbox.forget_old(self.record, places.now)
            do_what_is_due(places)  # the request sees the club as it stands now
            for notice in places.notices:
                notice.timed = True     # not caused by the call that happens to come next
            try:
                yield places
            except Refusal as refusal:
                if refusal.status == 409 and places.intent is not None:
                    by, action, member, trip, own = places.intent
                    self._log(places, by, action, member=member, trip=trip, own=own, refused=refusal.message)
                self._finish(places, before)  # a refusal changes nothing, but due work still counts
                raise
            do_what_is_due(places)  # and whatever it set in motion happens at once
            places.notices.extend(settle_all(self.record, self.settings, places.now))  # cabins
            self._finish(places, before)

    def _finish(self, places: TripPlaces, before: str) -> None:
        """Save, then post: a mail is never sent for a change that was not kept."""
        letters = self.post.write_letters(self.record, places.notices, places.now, places.doer)
        if letters or self._snapshot() != before:
            self._save()
        if letters:
            self.post.send_all(self.record, letters, places.now)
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
        places.doer = member.id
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
            second = checks.second_email(body) if "second_email" in body else None
            if second is not None and "@" in (body.get("email") or "") and same_address(second) == same_address(
                    str(body.get("email"))):
                raise Refusal(409, "That is already the member's first email address.", "second_email_same")
            if second is not None:
                refuse_address_if_taken(self.record, second, None, second=True)
            member = add_member(
                self.record,
                email=checks.text(body, "email", "email address") or "",
                name=checks.text(body, "name", "name") or "",
                phone=checks.text(body, "phone", "phone number", required=False) or "",
                organiser=checks.yes_or_no(body, "organiser", "organiser choice"),
            )
            member.second_email = second
            member.timezone = checks.zone_name(body.get("timezone"))
            member.known_as = checks.known_as(body)
            self._log(places, organiser, "added a member", member=member)
            return {"id": member.id}

    def show_me(self, caller: Caller) -> dict:
        with self._work() as places:
            me = self._who(places, caller)
            return self._me(me, places)

    def change_me(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            me = self._who(places, caller)
            if not any(key in body for key in ("timezone", "known_as", "second_email", "own_copies")):
                raise bad_request("Please give a timezone, a known_as, a second_email or own_copies.",
                                  "nothing_to_change")
            zone = checks.zone_name(body["timezone"]) if "timezone" in body else me.timezone
            known_as = checks.known_as(body) if "known_as" in body else me.known_as
            second = self._checked_second(me, body)
            copies = checks.own_copies(body) if "own_copies" in body else me.own_copies
            me.timezone, me.known_as, me.own_copies = zone, known_as, copies
            self._set_second(me, second)
            return self._me(me, places)

    def _checked_second(self, member: Member, body: dict) -> str | None:
        """The member's second address once `body` is applied (400 or 409 when it cannot be)."""
        if "second_email" not in body:
            return member.second_email
        second = checks.second_email(body)
        if second is not None and same_address(second) != same_address(member.second_email or ""):
            refuse_address_if_taken(self.record, second, member.id, second=True)
        return second

    def _set_second(self, member: Member, second: str | None) -> None:
        if (second or "").strip().lower() != (member.second_email or "").strip().lower():
            for token in [t for t, link in self.access.links.items()
                          if link["member_id"] == member.id and link.get("second")]:
                del self.access.links[token]      # a link sent to the old second address no longer works
        member.second_email = second

    def set_my_away(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            me = self._who(places, caller)
            return self._set_away(places, me, me, body)

    def set_away(self, caller: Caller, member_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None or not member.active:
                raise not_found("member")
            return self._set_away(places, organiser, member, body)

    def _set_away(self, places: TripPlaces, by: Member, member: Member, body: dict) -> dict:
        found = checks.away(body)
        if found != member.away:
            member.away = found
            self._log_call(places, by, "changed the times someone is away", member=member)
        coming = sorted((trip for trip in self.record.trips.values()
                         if not trip.cancelled and not trip.has_started(places.now) and trip.is_going(member.id)
                         and places.away_entry(trip, member.id) is not None),
                        key=lambda trip: (trip.starts_at, trip.id))
        return {"going": [{"id": trip.id, "title": trip.title} for trip in coming]}

    def _me(self, me: Member, places: TripPlaces) -> dict:
        today = local_date(places.now, me, self.settings.zone).isoformat()
        return {"away": [dict(a) for a in me.away if a["to"] >= today],
                "id": me.id, "name": me.entered_name, "known_as": me.known_as, "email": me.email,
                "phone": me.phone, "organiser": me.organiser, "timezone": me.timezone,
                "second_email": me.second_email, "own_copies": me.own_copies,
                "emergency": dict(me.emergency) if me.emergency else None}

    def set_my_emergency(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            me = self._who(places, caller)
            contact = checks.emergency_contact(body)
            if contact != me.emergency:
                me.emergency = contact
                self._log_call(places, me, "set an emergency contact", member=me)
            return {}

    def clear_my_emergency(self, caller: Caller) -> dict:
        with self._work() as places:
            me = self._who(places, caller)
            if me.emergency is not None:
                me.emergency = None
                self._log_call(places, me, "removed an emergency contact", member=me)
            return {}

    def set_emergency(self, caller: Caller, member_id: int, body: dict | None) -> dict:
        """An organiser sets (body given) or takes away (None) another member's emergency contact."""
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None or not member.active:
                raise not_found("member")
            contact = checks.emergency_contact(body) if body is not None else None
            if contact != member.emergency:
                member.emergency = contact
                self._log(places, organiser, "set an emergency contact" if contact else "removed an emergency contact",
                          member=member)
            return {}

    def trip_emergency(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            trip = self._trip(trip_id)
            people = []
            for booking in trip.going:
                member = self.record.member(booking.member_id)
                people.append({"member_id": booking.member_id, "name": member.name if member else "Former member",
                               "guest_name": booking.guest_name, "guests": booking.guest_names,
                               "emergency": dict(member.emergency) if member and member.emergency else None})
            return {"people": people}

    def change_member(self, caller: Caller, member_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None or not member.active:
                raise not_found("member")
            name = checks.text(body, "name", "name", required=False)
            phone = checks.text(body, "phone", "phone number", required=False)
            email = checks.text(body, "email", "email address", required=False)
            zone = checks.zone_name(body["timezone"]) if "timezone" in body else member.timezone
            known_as = checks.known_as(body) if "known_as" in body else member.known_as
            if name is not None and not name:
                raise bad_request("Please give a name for the member.", "name_required")
            if email is not None:
                if "@" not in email:
                    raise bad_request("Please give an email address for the member.", "email_required")
                refuse_address_if_taken(self.record, email, member.id)
                if member.second_email and same_address(member.second_email) == same_address(email):
                    raise Refusal(409, "That is the member's second email address already.", "email_taken")
            second = self._checked_second(member, body)
            if second is not None and email is not None and same_address(second) == same_address(email):
                raise Refusal(409, "That is already the member's first email address.", "second_email_same")
            if email is not None and same_address(email) != same_address(member.email):
                for token in [t for t, link in self.access.links.items() if link["member_id"] == member.id]:
                    del self.access.links[token]  # a link sent to the old address no longer works
            member.name = name if name is not None else member.name
            member.phone = phone if phone is not None else member.phone
            if email is not None and same_address(email) != same_address(member.email):
                member.former_emails.append(member.email)
            member.email = email if email is not None else member.email
            self._set_second(member, second)
            member.timezone = zone
            member.known_as = known_as
            self._log(places, organiser, "changed a member", member=member)
            return {}

    def merge_members(self, caller: Caller, member_id: int, body: dict) -> dict:
        """The double (`member_id`) goes; everything the club keeps under them is the member `into`'s."""
        with self._work() as places:
            organiser = self._organiser(places, caller)
            into = body.get("into")
            if isinstance(into, bool) or not isinstance(into, int):
                raise bad_request("Please give the number of the member to keep, as into.", "into_bad")
            if into == member_id:
                raise bad_request("A member cannot be merged into themselves.", "into_same")
            double, keeper = self.record.member(member_id), self.record.member(into)
            if double is None or not double.active or keeper is None or not keeper.active:
                raise not_found("member")
            self._intend(places, organiser, "merged two members", member=keeper, own=False)
            if organiser.id == double.id:
                raise Refusal(409, "You cannot merge yourself into someone else; ask another organiser.",
                              "merge_self")
            mark = len(places.notices)
            for trip in self.record.trips.values():
                gone = merge.pick_to_let_go(trip, double, keeper)
                if gone is None:
                    continue
                loser = gone.member_id
                if trip.is_open(places.now):
                    places.release_booking(trip, gone, alert=False)
                else:
                    trip.remove_booking(gone)
                if not trip.is_open(places.now):
                    merge.clear_let_go_from_trip(trip, self.record, loser)
            do_what_is_due(places)          # frees what the let-go bookings had taken on
            merge.take_over_details(keeper, double, self.record)
            if not keeper.second_email and double.second_email:
                keeper.second_email = double.second_email
            merge.rename_everywhere(self.record, self.access, double, keeper)
            places.notices[mark:] = [n for n in places.notices[mark:]
                                     if n.member_id not in (double.id, keeper.id)]
            places.notices[:mark] = [n for n in places.notices[:mark] if n.member_id != double.id]
            self._log(places, organiser, "merged two members", member=keeper)
            return {}

    def forget_member(self, caller: Caller, member_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None:
                if member_id in self.record.merged_away:
                    return {}
                raise not_found("member")
            if member.forgotten:
                return {}
            self._intend(places, organiser, "forgot a former member", member=member, own=False)
            if member.active:
                raise Refusal(409, "That person is still a member; remove them from the club first.",
                              "still_member")
            forgetting.refuse_if_needed(self.record, member, self.server.organiser_email, self._budget(places),
                                        places.now)
            self._log(places, organiser, "forgot a former member", member=member)
            forgetting.forget(self.record, self.access, member)
            return {}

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
            first_id, made = self._build_trips(body, organiser)
            self._add_trips(places, organiser, made)
            if "repeat" in body:
                return {"id": first_id, "ids": [trip.id for trip in made]}
            return {"id": first_id}

    def _build_trips(self, body: dict, organiser: Member) -> tuple[int, list[Trip]]:
        """The trips `POST /trips` would make, checked but not yet part of the club."""
        every, times = checks.repeat(body)
        first_start = checks.time(body, "starts_at", "start time")
        zone_name = checks.zone_name(body.get("timezone"))
        clock_zone = ZoneInfo(zone_name) if zone_name else self.settings.zone
        first_id = self.record.next_trip_id()
        made = []
        for number in range(times):
            shift = timedelta(days=every * number)
            try:
                starts_at = _same_clock_time(first_start, shift, clock_zone)
                trip = self._new_trip(body, organiser, first_id + number, starts_at, shift)
            except OverflowError:
                raise bad_request("That repeat reaches past the last date the club can keep.", "repeat_too_far")
            if times > 1:
                trip.series = first_id
            made.append(trip)
        return first_id, made

    def _add_trips(self, places: TripPlaces, organiser: Member, made: list[Trip]) -> None:
        for trip in made:
            self.record.trips[trip.id] = trip
            skip_sheet_if_late(trip, places)
            self._log(places, organiser, "created a trip", trip=trip)

    def _new_trip(self, body: dict, organiser: Member, trip_id: int, starts_at, shift: timedelta) -> Trip:
        trip = Trip(
            id=trip_id,
            title=self._title(body, required=True),
            starts_at=starts_at,
            places=checks.whole_number(body, "places", "number of places"),
            places_kept=checks.places_kept(body) or 0,
            duties=[{**d, "done_by": []} for d in checks.duties(body) or []],
            days=checks.days(body) or 1, needs_trips=checks.needs_trips(body) or 0, needs_trips_grade=checks.needs_trips_grade(body),
            needs_at_least=checks.needs_at_least(body), decide_by=_moved(checks.decide_by(body), shift),
            cancel_if_short=bool(checks.cancel_if_short(body)),
            leader_extra=bool(checks.leader_extra(body)),
            created_by=organiser.id,
            contacts=[organiser.id],
            meeting_point=checks.one_line(body, "meeting_point", "meeting point", 200) or "",
            reserve_limit=checks.reserve_limit(body),
            grade=checks.grade(body),
            distance_km=checks.distance_km(body),
            kit=checks.kit(body) or [],
            answers_by=_moved(checks.answers_by(body), shift),
            deposit_pence=checks.deposit(body), deposit_by=_moved(checks.deposit_by(body), shift),
            opens_on=_moved(checks.opens_on(body), shift), budget_pence=checks.budget(body),
            timezone=checks.zone_name(body.get("timezone")),
        )
        self._refuse_too_many_kept(trip.places_kept, trip.places)
        asked = checks.questions(body)
        if asked:
            if any(entry["id"] is not None for entry in asked):
                raise bad_request("A new trip has no questions to keep, so give none an id.", "question_id_bad")
            questions.start_with(trip, asked)
        return trip

    @staticmethod
    def _refuse_too_many_kept(kept: int, total: int) -> None:
        if kept > total:
            raise bad_request("More places cannot be kept back than the trip has.", "places_kept_too_many")

    def change_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            title = self._title(body, required=False)
            starts_at = checks.time(body, "starts_at", "start time", required=False)
            new_places = checks.whole_number(body, "places", "number of places", required=False)
            new_kept = checks.places_kept(body)
            new_needs_trips, new_needs_grade = checks.needs_trips(body), checks.needs_trips_grade(body)
            new_days = checks.days(body)
            new_duties = checks.duties(body)
            new_zone = checks.zone_name(body["timezone"]) if "timezone" in body else None
            new_extra = checks.leader_extra(body)
            new_needs, new_decide_by, new_cancel = (checks.needs_at_least(body), checks.decide_by(body),
                                                    checks.cancel_if_short(body))
            self._refuse_too_many_kept(trip.places_kept if new_kept is None else new_kept,
                                       trip.places if new_places is None else new_places)
            contacts = self._contacts(body)
            meeting_point = checks.one_line(body, "meeting_point", "meeting point", 200)
            new_limit = checks.reserve_limit(body)
            grade, distance = checks.grade(body), checks.distance_km(body)
            asked = checks.questions(body)
            new_questions = questions.with_ids(trip, asked) if asked is not None else None
            new_answers_by = checks.answers_by(body) if "answers_by" in body else None
            new_deposit = checks.deposit(body)
            new_deposit_by = checks.deposit_by(body)
            new_opens_on = checks.opens_on(body)
            new_budget = checks.budget(body)
            new_kit = checks.kit(body)
            if new_kit is not None:
                kit_desk.check_change(trip, new_kit)
                kit_desk.replace(trip, new_kit)
            if new_questions is not None:
                questions.replace(trip, new_questions)
            if "answers_by" in body:
                trip.answers_by = new_answers_by
            if "deposit" in body:
                trip.deposit_pence = new_deposit
            if "deposit_by" in body and new_deposit_by != trip.deposit_by:
                trip.deposit_by = new_deposit_by
                trip.deposit_told = []
            if "opens_on" in body:
                trip.opens_on = new_opens_on
            if "budget" in body:
                trip.budget_pence = new_budget
            if "reserve_limit" in body:
                trip.reserve_limit = new_limit
            if "grade" in body:
                trip.grade = grade
            if "distance_km" in body:
                trip.distance_km = distance
            if meeting_point is not None:
                trip.meeting_point = meeting_point
            details_changed = (title is not None and title != trip.title) or (
                starts_at is not None and starts_at != trip.starts_at)
            trip.title = title if title is not None else trip.title
            if "timezone" in body:
                trip.timezone = new_zone
            if starts_at is not None:
                for car in trip.cars:
                    car.leaves_at += starts_at - trip.starts_at
            trip.starts_at = starts_at or trip.starts_at
            if starts_at is not None and details_changed and not trip.sheet_sent:
                skip_sheet_if_late(trip, places)
            trip.contacts = contacts if contacts is not None else trip.contacts
            if details_changed:
                self._tell_everyone_booked(places, trip, tell.CHANGED)
            if new_kept is not None:
                trip.places_kept = new_kept
            if new_days is not None:
                trip.days = new_days
            if new_duties is not None:
                for member_id, name in duties.replace(trip, new_duties):
                    places.notices.append(Notice(tell.DUTY, member_id, trip.id,
                                                 {"duty": name, "action": "taken you off"}))
            if new_needs_trips is not None:
                trip.needs_trips = new_needs_trips
            if "needs_trips_grade" in body:
                trip.needs_trips_grade = new_needs_grade
            if "needs_at_least" in body:
                trip.needs_at_least = new_needs
            if "decide_by" in body and new_decide_by != trip.decide_by:
                trip.decide_by = new_decide_by
                trip.short_decided = False
            if new_cancel is not None:
                trip.cancel_if_short = new_cancel
            if new_extra is not None:
                trip.leader_extra = new_extra
            if new_places is not None:
                places.change_places(trip, new_places)
            places.fill_free_places(trip)
            self._log(places, organiser, "changed a trip", trip=trip)
            return {}

    def copy_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            original = self._trip(trip_id)
            starts_at = checks.time(body, "starts_at", "start time")
            also = body.get("with")
            if also is None:
                also = []
            if not isinstance(also, list) or any(item not in ("rooms", "meals", "arrangements") for item in also):
                raise bad_request('"with" must be a list holding "rooms", "meals" and "arrangements".', "with_bad")
            arranged = "arrangements" in also
            take_dates = body.get("dates", True)
            if not isinstance(take_dates, bool):
                raise bad_request('"dates" must be true or false.', "dates_bad")
            if starts_at <= places.now:
                raise bad_request("The new trip must start in the future.", "starts_at_past")
            trip = Trip(
                id=self.record.next_trip_id(), title=original.title, starts_at=starts_at,
                places=original.places, created_by=organiser.id,
                days=original.days, needs_trips=original.needs_trips, needs_trips_grade=original.needs_trips_grade,
                contacts=list(original.contacts),
                meeting_point=original.meeting_point, reserve_limit=original.reserve_limit,
                grade=original.grade, distance_km=original.distance_km,
                timezone=original.timezone,
            )
            if arranged:
                trip.kit = [dict(item) for item in original.kit]
                trip.deposit_pence, trip.budget_pence = original.deposit_pence, original.budget_pence
                trip.places_kept, trip.needs_at_least = original.places_kept, original.needs_at_least
                trip.cancel_if_short, trip.leader_extra = original.cancel_if_short, original.leader_extra
                trip.duties = duties.copy_of(original)
                questions.start_with(trip, questions.copy_of(original))
            dates = {}
            if arranged and take_dates:
                zone = self.settings.zone
                days = (starts_at.astimezone(zone).date() - original.starts_at.astimezone(zone).date()).days
                today = places.now.astimezone(zone).date().isoformat()
                for name in COPIED_DATES:
                    day = getattr(original, name)
                    if day is None:
                        continue
                    moved = _moved(day, timedelta(days=days))
                    dates[name] = moved if moved >= today else None
                    setattr(trip, name, dates[name])
            self.record.trips[trip.id] = trip
            skip_sheet_if_late(trip, places)
            if "rooms" in also and original.hut and original.hut.rooms:
                trip.hut = Hut(rooms=[Room.from_dict(room.to_dict()) for room in original.hut.rooms])
            plan = self.record.meal_plans.get(original.id)
            if "meals" in also and plan and plan.meals:
                copies = TripMeals()
                for meal in plan.meals:
                    fresh = Meal.from_dict({**meal.to_dict(), "id": copies.next_id, "cook": None,
                                            "shopper": None, "skipped": [], "date": None})
                    copies.meals.append(fresh)
                    copies.next_id += 1
                self.record.meal_plans[trip.id] = copies
            self._log(places, organiser, "copied a trip", trip=trip)
            left_out = [] if arranged else [name for name in ARRANGEMENTS if _is_set(original, name)]
            if arranged and not take_dates:
                left_out += [name for name in COPIED_DATES if getattr(original, name) is not None]
            elif not arranged:
                left_out += [name for name in COPIED_DATES if getattr(original, name) is not None]
            return {"id": trip.id, "dates": dates, "left_out": left_out}

    def cancel_trip(self, caller: Caller, trip_id: int, body: dict | None = None) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            body = body or {}
            if "series" in body and body["series"] != "rest":
                raise bad_request('series must be "rest" to cancel the rest of a series.', "series_bad")
            doomed = [trip]
            if "series" in body and trip.series is not None:
                doomed += sorted((t for t in self.record.trips.values()
                                  if t.series == trip.series and (t.starts_at, t.id) > (trip.starts_at, trip.id)
                                  and not t.has_started(places.now)), key=lambda t: (t.starts_at, t.id))
            for one in doomed:
                if not one.cancelled:
                    places.cancel(one)
                    self._log(places, organiser, "cancelled a trip", trip=one)
            return {}

    def show_waiting(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            trip = self._trip(trip_id)
            people = []
            for booking in trip.waiting:
                member = self.record.member(booking.member_id)
                people.append({"member_id": booking.member_id, "name": member.name if member else "Former member",
                               "guest_name": booking.guest_name, "guests": booking.guest_names,
                               "since": write_time(booking.since) if booking.since else None,
                               "away": places.away_entry(trip, booking.member_id) is not None,
                               "offered": places.may_accept(trip, booking.member_id)})
            return {"waiting": people}

    def order_waiting(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            wanted = body.get("member_ids") if isinstance(body, dict) else None
            if not isinstance(wanted, list) or any(isinstance(m, bool) or not isinstance(m, int) for m in wanted):
                raise bad_request("member_ids must be a list of member numbers.", "member_ids_bad")
            self._intend(places, organiser, "put the waiting list in a new order", trip=trip, own=False)
            if trip.cancelled:
                raise Refusal(409, "This trip has been cancelled, so its waiting list cannot be changed.", "trip_cancelled")
            if trip.has_started(places.now):
                raise Refusal(409, "This trip has already started, so its waiting list cannot be changed.", "trip_started")
            now_waiting = [b.member_id for b in trip.waiting]
            if len(wanted) != len(set(wanted)) or sorted(wanted) != sorted(now_waiting):
                raise Refusal(409, "That list is not the people now waiting, so the order is unchanged. "
                              "Please look at the waiting list again.", "waiting_changed")
            if wanted != now_waiting:
                by_member = {b.member_id: b for b in trip.waiting}
                trip.waiting[:] = [by_member[m] for m in wanted]
                self._log(places, organiser, "put the waiting list in a new order", trip=trip)
            return {}

    def send_feedback(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            if not feedback.may_send(trip, viewer):
                raise Refusal(403, "Only people who went on this trip can give feedback on it.", "not_on_trip")
            stars, comment = feedback.check(body)
            self._intend(places, viewer, "gave stars to a trip", member=viewer, trip=trip)
            feedback.refuse_if_closed(trip, viewer, places.now, self.settings.zone)
            before = next((e for e in trip.feedback if e["member_id"] == viewer.id), None)
            if before is not None:
                trip.feedback.remove(before)
            trip.feedback.append({"member_id": viewer.id, "stars": stars, "comment": comment,
                                  "at": write_time(places.now)})
            if stars <= feedback.LOW and (before is None or before["stars"] > feedback.LOW):
                places.notices.append(Notice(tell.LOW_STARS, None, trip.id, {
                    "stars": stars, "comment_line": f"\nComment: {comment}" if comment else ""}))
            self._log_call(places, viewer, "gave stars to a trip", member=viewer, trip=trip)
            return {}

    def show_feedback(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            leader = trip.leader_id == viewer.id
            may_send = feedback.may_send(trip, viewer)
            if not (viewer.organiser or leader or may_send):
                raise Refusal(403, "Only people who went on this trip can see its feedback.", "not_on_trip")
            rows = feedback.counted(self.record, trip)
            seen = viewer.organiser or len(rows) >= feedback.HIDE_BELOW
            reply: dict = {"count": len(rows), "average": feedback.average(rows) if seen else None}
            if viewer.organiser:
                reply["entries"] = [{"member_id": e["member_id"], "name": self._name_of(e["member_id"]),
                                     "stars": e["stars"], "comment": e["comment"], "at": e["at"]} for e in rows]
            elif leader:
                reply["entries"] = sorted(({"stars": e["stars"], "comment": e["comment"]} for e in rows),
                                          key=lambda e: (-e["stars"], e["comment"].casefold(), e["comment"])
                                          ) if seen else []
            if may_send:
                reply["mine"] = feedback.mine(trip, viewer)
            return reply

    def _name_of(self, member_id: int) -> str:
        member = self.record.member(member_id)
        return member.name if member else "Former member"

    def delete_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            self._intend(places, organiser, "deleted a trip", trip=trip, own=False)
            if not trip.cancelled and (trip.going or trip.waiting):
                raise Refusal(409, "People are going or waiting on this trip, so it cannot be deleted. "
                              "Cancel it first.", "trip_has_people")
            ledger = self.record.ledgers.get(trip.id)
            if ledger is not None and (ledger.costs or ledger.deposits or ledger.settled):
                raise Refusal(409, "This trip has costs, a deposit or settled accounts, so it cannot be deleted.",
                              "trip_has_money")
            if not trip.cancelled and trip.has_started(places.now):
                raise Refusal(409, "This trip has started, so it cannot be deleted.", "trip_started")
            self._log(places, organiser, "deleted a trip", trip=trip)
            self.record.deleted_trips.append({"id": trip.id, "title": trip.title,
                                              "starts_at": write_time(trip.starts_at),
                                              "deleted_at": write_time(places.now), "deleted_by": organiser.name})
            del self.record.trips[trip.id]
            self.record.ledgers.pop(trip.id, None)
            self.record.meal_plans.pop(trip.id, None)
            for key in [k for k in self.record.old_waiting_positions if k.startswith(f"{trip.id}:")]:
                del self.record.old_waiting_positions[key]
            places.notices[:] = [n for n in places.notices if n.trip_id != trip.id]
            return {}

    def deleted_trips(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return {"trips": [dict(entry) for entry in reversed(self.record.deleted_trips)]}

    def restore_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if trip.cancelled:
                places.restore(trip)
                self._log(places, organiser, "put a cancelled trip back on", trip=trip)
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

    def list_trips(self, caller: Caller, include_past: bool, grade: str | None = None,
                   series: str | None = None, for_me: str | None = None, asked: dict | None = None) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            find = finding.read(asked or {})
            if series is not None and not (series.isascii() and series.isdigit()):
                raise bad_request("The series must be a trip number.", "series_bad")
            if grade is not None and grade not in checks.GRADES:
                raise bad_request("The grade must be easy, moderate or hard.", "grade_bad")
            if for_me not in (None, "0", "1"):
                raise bad_request("for_me must be 1 (or 0).", "for_me_bad")
            trips = [trip for trip in self.record.trips.values()
                     if (include_past or not trip.has_started(places.now))
                     and (for_me != "1" or trip.booking_of(viewer.id) is not None
                          or (history.walks_missing(self.record, viewer, trip, places.now) == 0
                              and places.away_entry(trip, viewer.id) is None))
                     and (grade is None or trip.grade == grade)
                     and (series is None or trip.series == int(series))
                     and finding.matches(trip, find, viewer, places)]
            trips.sort(key=lambda trip: (trip.starts_at, trip.id))
            more = None
            if find.after is not None:
                start = self.record.trips.get(find.after)
                if start is None:
                    raise bad_request("after must be the number of a trip.", "after_bad")
                trips = [t for t in trips if (t.starts_at, t.id) > (start.starts_at, start.id)]
            if find.limit is not None:
                more = len(trips) > find.limit
                trips = trips[:find.limit]
            reply = {"trips": [trip_summary(trip, viewer, places) for trip in trips]}
            if more is not None:
                reply["more"] = more
            return reply

    def stats(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            coming = [trip for trip in self.record.trips.values() if trip.is_open(places.now)]
            return {"members": sum(1 for member in self.record.members.values() if member.active),
                    "upcoming_trips": len(coming),
                    "places": sum(trip.places for trip in coming),
                    "places_taken": sum(trip.places_taken() for trip in coming),
                    "waiting": sum(len(trip.waiting) for trip in coming),
                    "no_shows": sum(register.no_shows(trip) for trip in self.record.trips.values()
                                    if trip.has_started(places.now) and not trip.cancelled)}

    def rates(self, caller: Caller) -> dict:
        with self._work() as places:
            self._who(places, caller)
            return {"rates": dict(self.settings.exchange_rates)}

    def trip_sheet(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            if not viewer.organiser and trip.leader_id != viewer.id:
                raise organisers_only()
            return {"text": sheet_text(self.record, trip, self.settings, viewer)}

    def set_leader(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if "member_id" not in body:
                raise bad_request("Please give the member_id of the leader, or null for none.", "member_id_required")
            wanted = body["member_id"]
            if wanted is not None and (isinstance(wanted, bool) or not isinstance(wanted, int)):
                raise bad_request("The member_id must be a whole number or null.", "member_id_bad")
            self._intend(places, organiser, "named a leader" if wanted is not None else "cleared the leader",
                         member=self.record.member(wanted if wanted is not None else trip.leader_id)
                         if (wanted if wanted is not None else trip.leader_id) is not None else None,
                         trip=trip, own=False)
            if trip.cancelled or trip.has_started(places.now):
                raise Refusal(409, "The leader of a trip that is cancelled or has started cannot change.", "trip_closed")
            if wanted is not None and not trip.is_going(wanted):
                raise Refusal(409, "The leader must be going on the trip.", "leader_not_going")
            if wanted == trip.leader_id:
                return {}
            before = self.record.member(trip.leader_id) if trip.leader_id is not None else None
            trip.leader_id = wanted
            leader = self.record.member(wanted) if wanted is not None else None
            if leader is not None and leader.id != organiser.id:
                places.notices.append(Notice(tell.LEADER_NAMED, leader.id, trip.id))
            self._log(places, organiser, "named a leader" if leader else "cleared the leader",
                      member=leader or before, trip=trip)
            return {}

    def _register_keeper(self, places: TripPlaces, caller: Caller, trip_id: int) -> tuple[Member, Trip]:
        viewer = self._who(places, caller)
        trip = self._trip(trip_id)
        if not viewer.organiser and trip.leader_id != viewer.id:
            raise Refusal(403, "Only organisers and the leader of the trip can use its register.", "not_leader")
        return viewer, trip

    def mark_register(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            keeper, trip = self._register_keeper(places, caller, trip_id)
            present, absent, guests_absent = register.check_lists(trip, body)
            self._intend(places, keeper, "marked the register", trip=trip)
            if trip.cancelled:
                raise Refusal(409, "The trip is cancelled, so it has no register.", "trip_cancelled")
            if places.now < trip.starts_at - timedelta(hours=2):
                raise Refusal(409, "The register opens 2 hours before the trip starts.", "register_not_open")
            def marks_of():
                return [(b.present, tuple(g.absent for g in b.guests)) for b in trip.going]
            marks = marks_of()
            register.mark(trip, present, absent, guests_absent)
            if marks != marks_of():
                self._log_call(places, keeper, "marked the register", trip=trip)
            return {}

    def show_register(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer, trip = self._register_keeper(places, caller, trip_id)
            people = []
            for booking in trip.going:
                member = self.record.member(booking.member_id)
                people.append({"member_id": booking.member_id,
                               "name": name_for(viewer, member) if member else "Former member",
                               "guest_name": booking.guest_name, "guests": booking.guest_names,
                               "present": booking.present,
                               "guest_present": register.guest_present(booking),
                               "guests_present": register.guests_present(booking)})
            return {"people": people, **register.counts(trip)}

    def my_history(self, caller: Caller, query: dict | None = None) -> dict:
        with self._work() as places:
            me = self._who(places, caller)
            year = history.check_year(query)
            return history.history_of(self.record, me, me, self.settings.zone, places.now, year)

    def member_history(self, caller: Caller, member_id: int, query: dict | None = None) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None or not member.active:
                raise not_found("member")
            year = history.check_year(query)
            return history.history_of(self.record, member, organiser, self.settings.zone, places.now, year)

    def show_note(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            if not trip.is_going(viewer.id):
                raise Refusal(403, "Only people going on the trip can have its joining note.", "not_going")
            return {"text": joining_note.text(self.record, trip, viewer, self.settings)}

    def answer_questions(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            trip = self._trip(trip_id)
            member = asker
            if "member_id" in body:
                wanted = body["member_id"]
                if isinstance(wanted, bool) or not isinstance(wanted, int):
                    raise bad_request("The member_id must be a whole number.", "member_id_bad")
                if wanted != asker.id:
                    if not asker.organiser:
                        raise organisers_only()
                    member = self.record.member(wanted)
                    if member is None:
                        raise not_found("member")
            replies = questions.check_answers(trip, body.get("answers"))
            self._intend(places, asker, "answered a trip's questions for a member" if member.id != asker.id
                         else "answered a trip's questions", member=member, trip=trip)
            if trip.booking_of(member.id) is None:
                raise Refusal(409, "Only people booked on the trip can answer its questions.", "not_booked")
            if trip.cancelled:
                raise Refusal(409, "The trip is cancelled, so its questions cannot be answered.", "trip_closed")
            if not asker.organiser and questions.too_late(trip, asker, places.now, self.settings.zone):
                raise Refusal(409, "The last day to answer the questions has passed.", "answers_closed")
            before = dict(trip.answers.get(member.id, {}))
            questions.keep(trip, member.id, replies)
            if dict(trip.answers.get(member.id, {})) != before:
                self._log_call(places, asker, "answered a trip's questions for a member" if member.id != asker.id
                               else "answered a trip's questions", member=member, trip=trip)
            return {}

    def show_answers(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            if not viewer.organiser:
                if trip.booking_of(viewer.id) is None:
                    raise Refusal(403, "Only organisers and people booked on the trip can see its answers.",
                                  "not_on_trip")
                return {"answers": {str(n): r for n, r in trip.answers.get(viewer.id, {}).items()}}
            people = []
            for status, bookings in (("going", trip.going), ("waiting", trip.waiting)):
                for booking in bookings:
                    member = self.record.member(booking.member_id)
                    people.append({
                        "member_id": booking.member_id, "name": name_for(viewer, member) if member else "Former member",
                        "status": status,
                        "answers": {str(n): r for n, r in trip.answers.get(booking.member_id, {}).items()},
                        "missing": questions.missing(trip, booking.member_id)})
            return {"people": people, "counts": questions.counts(trip)}

    def _holders(self, trip: Trip, name: str) -> list[int]:
        """Who has some of the item: those going in sign-up order, then those it is kept for."""
        going = [b.member_id for b in trip.going if kit_desk.count_of(trip, name, b.member_id)]
        kept = sorted((m for m in trip.kept if not trip.is_going(m) and kit_desk.count_of(trip, name, m)),
                      key=lambda m: (trip.kept[m], m))
        return going + kept

    def _kit_view(self, trip: Trip, viewer: Member, organiser: bool, now) -> dict:
        kit = []
        for item in kit_desk.entries(trip):
            entry = {**item, "mine": kit_desk.count_of(trip, item["name"], viewer.id)}
            if organiser:
                entry["taken_by"] = [
                    {"member_id": member_id, "name": self.record.member(member_id).name,
                     "count": kit_desk.count_of(trip, item["name"], member_id),
                     "returned": kit_back.returned(trip, item["name"], member_id),
                     "lost": kit_back.lost(trip, item["name"], member_id),
                     "out": kit_back.out(trip, item["name"], member_id, now),
                     "kept_until": write_time(trip.kept_until(member_id)) if trip.kept_until(member_id) else None}
                    for member_id in self._holders(trip, item["name"])]
            kit.append(entry)
        return {"kit": kit}

    def show_kit(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            if not viewer.organiser and not trip.is_going(viewer.id):
                raise Refusal(403, "Only organisers and people going on this trip can see its kit.", "not_on_trip")
            return self._kit_view(trip, viewer, viewer.organiser, places.now)

    def take_kit(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            trip = self._trip(trip_id)
            name, count = body.get("name"), body.get("count")
            if not isinstance(name, str):
                raise bad_request("Please give the name of the kit.", "kit_name_bad")
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise bad_request("The count must be a whole number, 0 or more.", "kit_count_bad")
            member, for_other = self._member_acted_for(asker, body)
            item = next((i for i in trip.kit if trip.kit_key(i["name"]) == trip.kit_key(name)), None)
            if item is None:
                raise not_found("kit")
            self._intend(places, asker, "changed the kit someone has" if for_other else "took or gave back kit",
                         member=member, trip=trip)
            if trip.cancelled or trip.has_started(places.now):
                raise Refusal(409, "Kit cannot be taken on a trip that is cancelled or has started.", "trip_closed")
            booking = trip.booking_of(member.id) if trip.is_going(member.id) else None
            if booking is None:
                raise Refusal(409, "Only people going on the trip can take kit.", "not_going")
            if count > booking.seats:
                raise Refusal(409, "That is more than one each, or one more for each guest.", "kit_too_many")
            before = kit_desk.count_of(trip, item["name"], member.id)
            if count - before > trip.kit_free(item):
                raise Refusal(409, "There is not that much of it left.", "kit_short")
            if count != before:
                kit_desk.set_count(trip, item["name"], member.id, count)
                self._log_call(places, asker, "changed the kit someone has" if for_other else "took or gave back kit",
                               member=member, trip=trip)
            return self._kit_view(trip, member, False, places.now)

    def _kit_back_call(self, places, caller: Caller, trip_id: int, body: dict, lost: bool):
        by = self._who(places, caller)
        trip = self._trip(trip_id)
        allowed = by.organiser or (not lost and trip.leader_id == by.id)
        if not allowed:
            raise Refusal(403, "Only organisers " + ("" if lost else "and the leader of the trip ")
                          + "can say what kit came back.", "not_allowed")
        name, count, member_id = body.get("name"), body.get("count"), body.get("member_id")
        if not isinstance(name, str):
            raise bad_request("Please give the name of the kit.", "kit_name_bad")
        if isinstance(count, bool) or not isinstance(count, int) or count < (1 if lost else 0):
            raise bad_request("The count must be a whole number, " + ("1" if lost else "0") + " or more.",
                              "kit_count_bad")
        if isinstance(member_id, bool) or not isinstance(member_id, int):
            raise bad_request("Please give the member_id of the person.", "member_id_required")
        pence = paid_by = None
        if lost:
            try:
                pence = parse_amount(body.get("price")) if body.get("price") is not None else None
            except BadAmount as problem:
                raise bad_request(str(problem), "price_bad")
            if pence is None or pence < 1:
                raise bad_request("Please give the price of one, more than nothing.", "price_bad")
            paid_by = body.get("paid_by")
            if isinstance(paid_by, bool) or not isinstance(paid_by, int) or self.record.member(paid_by) is None:
                raise bad_request("Please give the member number of who paid, in paid_by.", "paid_by_bad")
        member = self.record.member(member_id)
        if member is None:
            raise not_found("member")
        item = next((i for i in trip.kit if trip.kit_key(i["name"]) == trip.kit_key(name)), None)
        if item is None:
            raise not_found("kit")
        return by, trip, member, item, count, pence, paid_by

    def kit_returned(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            by, trip, member, item, count, _, _ = self._kit_back_call(places, caller, trip_id, body, False)
            self._intend(places, by, "recorded kit brought back", member=member, trip=trip)
            self._kit_back_refuse_early(places, trip)
            name = item["name"]
            if count + kit_back.lost(trip, name, member.id) > kit_back.taken(trip, name, member.id):
                raise Refusal(409, "That is more than they have of it.", "kit_too_many")
            if count != kit_back.returned(trip, name, member.id):
                kit_back.set_returned(trip, name, member.id, count)
                self._log_call(places, by, "recorded kit brought back", member=member, trip=trip)
            return {}

    def kit_lost(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            by, trip, member, item, count, pence, paid_by = self._kit_back_call(places, caller, trip_id, body, True)
            self._intend(places, by, "recorded kit that will not come back", member=member, trip=trip)
            self._kit_back_refuse_early(places, trip)
            name = item["name"]
            gone = kit_back.returned(trip, name, member.id) + kit_back.lost(trip, name, member.id) + count
            if gone > kit_back.taken(trip, name, member.id):
                raise Refusal(409, "That is more than they have of it.", "kit_too_many")
            cost_id = self._budget(places).add_lost_kit_cost(trip, by, name, pence * count, paid_by, member.id)
            kit_back.add_lost(trip, name, member.id, count)
            self._log_call(places, by, "recorded kit that will not come back", member=member, trip=trip)
            return {"cost_id": cost_id}

    def _kit_back_refuse_early(self, places, trip: Trip) -> None:
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so no kit is out.", "trip_cancelled")
        if not trip.has_started(places.now):
            raise Refusal(409, "This trip has not started yet, so no kit is out.", "trip_not_started")

    def release_kept(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            member_id = body.get("member_id") if isinstance(body, dict) else None
            if isinstance(member_id, bool) or not isinstance(member_id, int):
                raise bad_request("Please give the member_id of the person.", "member_id_required")
            member = self.record.member(member_id)
            if member is None:
                raise not_found("member")
            self._intend(places, organiser, "freed what was kept for someone", member=member, trip=trip, own=False)
            if trip.kept_until(member_id) is None:
                raise Refusal(409, "Nothing is kept for that person.", "nothing_kept")
            del trip.kept[member_id]       # the work after this call frees it and sends the mails
            self._log_call(places, organiser, "freed what was kept for someone", member=member, trip=trip)
            return {}

    def kit_out(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            found = []
            for trip in sorted(self.record.trips.values(), key=lambda t: (t.starts_at, t.id)):
                for member_id, name, count in kit_back.rows(trip, places.now):
                    member = self.record.member(member_id)
                    found.append({"trip_id": trip.id, "title": trip.title, "member_id": member_id,
                                  "name": member.name if member else "Former member", "item": name, "count": count})
            return {"out": found}

    def show_duties(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            if not viewer.organiser and not trip.is_going(viewer.id):
                raise Refusal(403, "Only organisers and people going on this trip can see its duties.", "not_on_trip")
            out = []
            for duty in trip.duties:
                people = [{"member_id": m, "name": name_for(viewer, member),
                           "kept_until": write_time(trip.kept_until(m)) if trip.kept_until(m) else None}
                          for m in sorted(duty["done_by"], key=lambda m: trip.kept_until(m) is not None)
                          if (member := self.record.member(m)) is not None]
                out.append({"name": duty["name"], "people": duty["people"],
                            "free": duty["people"] - len(duty["done_by"]), "done_by": people})
            return {"duties": out}

    def take_duty(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            name = body.get("name") if isinstance(body, dict) else None
            if not isinstance(name, str) or not name.strip():
                raise bad_request("Please give the name of the duty.", "duty_name_bad")
            take = body.get("take", True)
            if not isinstance(take, bool):
                raise bad_request("take must be true or false.", "take_bad")
            member, for_other = self._member_acted_for(asker, body)
            trip = self._trip(trip_id)
            duty = duties.find(trip, name)
            if duty is None:
                raise not_found("duty")
            self._intend(places, asker, "changed the duties someone has" if for_other
                         else "took or left a duty", member=member, trip=trip)
            if trip.cancelled or trip.has_started(places.now):
                raise Refusal(409, "Duties cannot be changed on a trip that is cancelled or has started.",
                              "trip_closed")
            if not trip.is_going(member.id):
                raise Refusal(409, "Only people going on the trip can do a duty on it.", "not_going")
            has = member.id in duty["done_by"]
            if take and not has:
                if len(duty["done_by"]) >= duty["people"]:
                    raise Refusal(409, "That duty already has all the people it wants.", "duty_full")
                duty["done_by"].append(member.id)
            elif not take and has:
                duty["done_by"].remove(member.id)
            else:
                return {}
            places.notices.append(Notice(tell.DUTY, member.id, trip.id, {
                "duty": duty["name"], "action": "put you down for" if take else "taken you off"}))
            self._log_call(places, asker, "changed the duties someone has" if for_other
                           else "took or left a duty", member=member, trip=trip)
            return {}

    def send_message(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            sender = self._who(places, caller)
            trip = self._trip(trip_id)
            if not sender.organiser and trip.leader_id != sender.id:
                raise Refusal(403, "Only organisers and the leader of the trip can write to its people.", "not_allowed")
            text = body.get("text")
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
                raise bad_request("The text must be 1 to 2000 characters.", "text_bad")
            to = body.get("to", "going")
            if to not in ("going", "waiting", "everyone"):
                raise bad_request("Write to going, waiting or everyone.", "to_bad")
            if to != "going" and not sender.organiser:
                raise Refusal(403, "The leader may write to the people going only.", "not_allowed")
            readers = ([b.member_id for b in trip.going] if to in ("going", "everyone") else []) + \
                      ([b.member_id for b in trip.waiting] if to in ("waiting", "everyone") else [])
            text = text.strip()
            number = max((m["id"] for m in trip.messages), default=0) + 1
            trip.messages.append({"id": number, "at": write_time(places.now), "from_id": sender.id,
                                  "to": to, "text": text})
            for member_id in readers:
                reader = self.record.member(member_id)
                if reader is not None and reader.active:
                    places.notices.append(Notice(tell.MESSAGE, reader.id, trip.id,
                                                 {"text": text, "sender": name_for(reader, sender)}))
            self._log_call(places, sender, "wrote to a trip", trip=trip)
            return {"id": number}

    def read_messages(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            if viewer.organiser:
                seen = ("going", "waiting", "everyone")
            elif trip.is_going(viewer.id):
                seen = ("going", "everyone")
            elif trip.waiting_position(viewer.id) is not None:
                seen = ("waiting", "everyone")
            else:
                raise Refusal(403, "Only people booked on this trip can read its messages.", "not_on_trip")
            return {"messages": [{"id": m["id"], "at": m["at"], "from_name": name_for(viewer, self.record.member(m["from_id"])),
                                  "to": m["to"], "text": m["text"]}
                                 for m in trip.messages if m["to"] in seen]}

    def my_trips(self, caller: Caller, query: dict | None = None) -> dict:
        with self._work() as places:
            me = self._who(places, caller)
            day = checks.calendar_date(query["date"][0]) if query and query.get("date") else None
            mine = [trip for trip in self.record.trips.values()
                    if trip.booking_of(me.id) and trip.is_open(places.now)]
            mine.sort(key=lambda trip: (trip.starts_at, trip.id))
            entries = [self._my_entry(trip, me, places) for trip in mine]
            return {"trips": [entry for entry in entries
                              if day is None or entry["date"] <= day <= entry["last_day"]]}

    def _my_entry(self, trip: Trip, me: Member, places: TripPlaces) -> dict:
        hut = trip.hut
        entry = {"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
                 "meeting_point": trip.meeting_point, "status": places.standing(trip, me.id)["status"],
                 "grade": trip.grade, "distance_km": trip.distance_km, "short_by": enough.short_by(trip),
                 "bed": bool(trip.booking_of(me.id).bed),
                 "deposit_missing_pence": deposit_watch.missing_pence(self.record, trip, me.id),
                 "date": trip_date(trip, me, self.settings.zone).isoformat(),
                 "days": trip.days, "last_day": last_day(trip, me, self.settings.zone),
                 "away": places.away_entry(trip, me.id) is not None,
                 "room": None if hut is None or hut.held else hut.assigned.get(me.id)}
        if entry["status"] != "going":
            entry["position"] = trip.waiting_position(me.id)
        return entry

    def show_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            return trip_in_full(trip, viewer, places)

    def remove_guest(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            trip = self._trip(trip_id)
            member, for_someone_else = self._member_acted_for(asker, body)
            named = checks.text(body, "name", "guest's name", required=False)
            self._intend(places, asker, "took a guest off a booking", member=member, trip=trip)
            if trip.cancelled or trip.has_started(places.now):
                raise Refusal(409, "This trip is cancelled or has started, so a guest cannot be taken off now.",
                              "trip_closed")
            booking = trip.booking_of(member.id)
            if booking is None:
                raise Refusal(409, "There is no booking on this trip to take a guest off.", "no_booking")
            if not booking.guest_name:
                raise Refusal(409, "This booking has no guest.", "no_guest")
            if named is not None and booking.guest_named(named) is None:
                raise Refusal(409, "This booking has no guest of that name.", "no_such_guest")
            guest = booking.guest_named(named).name if named is not None else booking.guest_name
            booking.drop_guest(guest if named is not None else None)
            places.fill_free_places(trip)
            places.notices.append(Notice(tell.GUEST_OFF, member.id, trip.id, {"guest_name": guest}))
            self._log_call(places, asker, "took a guest off a booking", member=member, trip=trip)
            return places.booking_reply(trip, member.id)

    def close_signups(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            who, trip = self._keeper_of_signups(places, caller, trip_id)
            reason = body.get("reason") if isinstance(body, dict) else None
            if reason is not None:
                if (not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 200
                        or "\n" in reason or "\r" in reason):
                    raise bad_request("The reason must be one line of 1 to 200 characters, or null.", "reason_bad")
                reason = reason.strip()
            if not trip.signups_closed:
                self._intend(places, who, "closed sign-ups by hand", trip=trip)
            elif reason is not None and reason != trip.closed_reason:
                self._intend(places, who, "changed the reason sign-ups are closed", trip=trip)
            self._refuse_if_trip_over(places, trip)
            if not trip.signups_closed:
                trip.signups_closed, trip.closed_reason = True, reason
                self._log_call(places, who, "closed sign-ups by hand", trip=trip)
            elif reason is not None and reason != trip.closed_reason:
                trip.closed_reason = reason
                self._log_call(places, who, "changed the reason sign-ups are closed", trip=trip)
            return {}

    def open_signups(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            who, trip = self._keeper_of_signups(places, caller, trip_id)
            if trip.signups_closed:
                self._intend(places, who, "opened sign-ups by hand", trip=trip)
            self._refuse_if_trip_over(places, trip)
            if trip.signups_closed:
                trip.signups_closed, trip.closed_reason = False, None
                self._log_call(places, who, "opened sign-ups by hand", trip=trip)
            return {}

    def _keeper_of_signups(self, places: TripPlaces, caller: Caller, trip_id: int) -> tuple[Member, Trip]:
        who = self._who(places, caller)
        trip = self._trip(trip_id)
        if not who.organiser and trip.leader_id != who.id:
            raise Refusal(403, "Only organisers and the leader of the trip can close or open its sign-ups.",
                          "not_leader")
        return who, trip

    def _refuse_if_trip_over(self, places: TripPlaces, trip: Trip) -> None:
        if trip.cancelled or trip.has_started(places.now):
            raise Refusal(409, "This trip is cancelled or has started, so its sign-ups cannot be closed or opened.",
                          "trip_closed")

    def watch_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            wanted = body.get("watch", True)
            if not isinstance(wanted, bool):
                raise bad_request("watch must be true or false.", "watch_bad")
            if not wanted:
                if viewer.id in trip.watchers:
                    trip.watchers.remove(viewer.id)
                    self._log_call(places, viewer, "took back a request to be told when a trip opens",
                                   member=viewer, trip=trip)
                return {}
            if viewer.id not in trip.watchers:
                self._intend(places, viewer, "asked to be told when a trip opens", member=viewer, trip=trip)
            if trip.booking_of(viewer.id) is not None:
                raise Refusal(409, "You already have a booking on this trip.", "already_booked")
            if trip.cancelled or trip.has_started(places.now):
                raise Refusal(409, "This trip is cancelled or has started, so there is nothing to wait for.",
                              "trip_closed")
            if not places.waiting_to_open(trip, viewer):
                raise Refusal(409, "Sign-ups for this trip are open to you already.", "already_open")
            if viewer.id not in trip.watchers:
                trip.watchers.append(viewer.id)
                self._log_call(places, viewer, "asked to be told when a trip opens", member=viewer, trip=trip)
            return {}

    def sign_up(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            guests = self._guests_of(body)
            bed = body.get("bed")
            if "bed" in body and not isinstance(bed, bool):
                raise bad_request("The bed must be true or false.", "bed_bad")
            use_kept = body.get("use_kept", False)
            if "use_kept" in body:
                if not asker.organiser:
                    raise organisers_only()
                if not isinstance(use_kept, bool):
                    raise bad_request("use_kept must be true or false.", "use_kept_bad")
            trip = self._trip(trip_id)
            reply = places.sign_up(trip, member, guests, for_someone_else, bed, use_kept,
                                   by_organiser=asker.organiser)
            if for_someone_else:
                self._log(places, asker, "signed up a member", member=member, trip=trip)
            return reply

    def sign_up_group(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """An organiser signs up many members in the order given; see Change 66."""
        with self._work() as places:
            asker = self._organiser(places, caller)
            trip = self._trip(trip_id)
            people = body.get("people") if isinstance(body, dict) else None
            if not isinstance(people, list) or not 1 <= len(people) <= 30:
                raise bad_request("Please give a list of 1 to 30 people to sign up.", "people_bad")
            entries = []
            for entry in people:
                if not isinstance(entry, dict):
                    raise bad_request("Each person must be given as an object with a member_id.", "people_bad")
                wanted = entry.get("member_id")
                if isinstance(wanted, bool) or not isinstance(wanted, int):
                    raise bad_request("The member_id must be a whole number.", "member_id_bad")
                member = self.record.member(wanted)
                if member is None or not member.active:
                    raise bad_request("Somebody in the list is not a member.", "not_a_member")
                if any(m.id == member.id for m, *_ in entries):
                    raise bad_request("The same member is in the list twice.", "people_twice")
                guests = self._guests_of(entry)
                bed = entry.get("bed")
                if "bed" in entry and not isinstance(bed, bool):
                    raise bad_request("The bed must be true or false.", "bed_bad")
                entries.append((member, guests, bed))
            flags = {}
            for key in ("all_or_none", "together"):
                flags[key] = body.get(key, False)
                if not isinstance(flags[key], bool):
                    raise bad_request(f"{key} must be true or false.", f"{key}_bad")
            self._intend(places, asker, "signed up a member", trip=trip, own=False)
            if trip.cancelled:
                raise Refusal(409, "This trip has been cancelled, so nobody can be signed up.", "trip_cancelled")
            if trip.has_started(places.now):
                raise Refusal(409, "This trip has already started, so nobody can be signed up.", "trip_started")
            if flags["all_or_none"]:
                trial = copy.deepcopy(trip)
                noticed = len(places.notices)
                old_places = dict(self.record.old_waiting_positions)
                try:
                    for member, guests, bed in entries:
                        if trial.booking_of(member.id) is not None:
                            continue
                        try:
                            places.sign_up(trial, member, guests, member.id != asker.id, bed, by_organiser=True)
                        except Refusal as refusal:
                            raise Refusal(409, f"{member.name} could not be signed up ({refusal.message}) "
                                          "so nobody was.", "all_or_none")
                    for member, *_ in entries:
                        if not trial.is_going(member.id) and trip.booking_of(member.id) is None:
                            raise Refusal(409, f"{member.name} would have to wait, so nobody was signed up.",
                                          "all_or_none")
                finally:
                    del places.notices[noticed:]
                    self.record.old_waiting_positions.clear()
                    self.record.old_waiting_positions.update(old_places)
            results = []
            for member, guests, bed in entries:
                result = {"member_id": member.id}
                if trip.booking_of(member.id) is None:
                    try:
                        places.sign_up(trip, member, guests, member.id != asker.id, bed, by_organiser=True)
                    except Refusal as refusal:
                        result.update(status="refused", message=refusal.message)
                    else:
                        self._log_call(places, asker, "signed up a member", member=member, trip=trip)
                results.append(result)
            booked = []
            for result in results:
                if result.get("status") == "refused":
                    continue
                result.update(places.booking_reply(trip, result["member_id"]))
                booked.append(result["member_id"])
            if flags["together"] and len(booked) >= 2:
                hut = hut_of(trip)
                merged = set(booked).union(*[set(g) for g in hut.groups if set(g) & set(booked)])
                hut.groups = [g for g in hut.groups if not set(g) & set(booked)] + [sorted(merged)]
            return {"results": results}

    def transfer(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            target_id = body.get("to")
            if isinstance(target_id, bool) or not isinstance(target_id, int):
                raise bad_request("Please give the trip to move to, by its trip number.", "to_bad")
            if target_id == trip_id:
                raise bad_request("Please give a different trip to move to.", "to_same")
            member, for_someone_else = self._member_acted_for(asker, body)
            trip, target = self._trip(trip_id), self._trip(target_id)
            self._intend(places, asker, "moved a member to another trip" if for_someone_else
                         else "changed to another trip", member=member, trip=trip)
            booking = trip.booking_of(member.id)
            if booking is None:
                raise Refusal(409, "There is no booking on this trip to move.", "no_booking")
            if target.booking_of(member.id) is not None:
                raise Refusal(409, "There is already a booking on the other trip.", "already_booked")
            for one in (trip, target):
                if one.cancelled:
                    raise Refusal(409, f"{one.title} has been cancelled, so nobody can be moved from or to it.",
                                  "trip_cancelled")
                if one.has_started(places.now):
                    raise Refusal(409, f"{one.title} has already started, so nobody can be moved from or to it.",
                                  "trip_started")
            ahead = [b.member_id for b in trip.going[:trip.going.index(booking)]] if booking in trip.going else []
            late = trip.is_going(member.id) and places.in_late_window(trip)
            heads = booking.seats
            mark = len(places.notices)
            try:
                places.sign_up(target, member, [{"name": g.name, "diet": g.diet, "allergies": list(g.allergies)}
                                                for g in booking.guests], for_someone_else, booking.bed,
                               by_organiser=asker.organiser, leaving=trip.id)
            except Refusal as refusal:
                raise Refusal(409, refusal.message, refusal.code) if refusal.status != 409 else refusal
            places.notices[mark:] = [n for n in places.notices[mark:] if not (
                n.member_id == member.id and n.kind in (tell.BOOKED, tell.PUT_ON_WAITING))]
            places.release_booking(trip, booking)
            if late:
                self._budget(places).note_late_drop(trip, member.id, heads, ahead)
            self._budget(places).move_deposit(trip, target, member.id)
            reply = places.booking_reply(target, member.id)
            standing = ("You are going." if reply["status"] == "going"
                        else f"You are number {reply['position']} on the waiting list.")
            places.notices.append(Notice(tell.TRANSFERRED, member.id, trip.id, {
                "new_trip_title": target.title, "new_trip_time": target.starts_at, "standing_text": standing,
                "new_trip_timezone": target.timezone}))
            self._log_call(places, asker, "moved a member to another trip" if for_someone_else
                           else "changed to another trip", member=member, trip=trip)
            return reply

    def _guests_of(self, body: dict) -> list[dict]:
        """The guests asked for: `guests` (a list of objects) or the single `guest_name` of old; or a 400."""
        name = checks.text(body, "guest_name", "guest's name", required=False) or None
        if "guests" not in body:
            diet, allergies = self._guest_food(body)
            if not name and diet is None and allergies is None:
                return []
            return [{"name": name, "diet": diet, "allergies": allergies, "legacy": True}]
        if name:
            raise bad_request("Give the guests as a list, or one guest_name, not both.", "guests_and_guest_name")
        raw = body["guests"]
        if not isinstance(raw, list):
            raise bad_request("The guests must be a list.", "guests_bad")
        found = []
        for entry in raw:
            if not isinstance(entry, dict):
                raise bad_request("Each guest must be an object with a name.", "guests_bad")
            guest = checks.text(entry, "name", "guest's name", required=False)
            if not guest:
                raise bad_request("Please give the guest's name.", "guests_bad")
            if any(f["name"].lower() == guest.lower() for f in found):
                raise bad_request("The same guest is in the list twice.", "guests_twice")
            diet, allergies = self._guest_food({"guest_diet": entry.get("diet"),
                                                "guest_allergies": entry.get("allergies")})
            found.append({"name": guest, "diet": diet, "allergies": allergies})
        limit = self.settings.guest_limit
        if found and limit < 1:
            raise bad_request("This club does not take guests on its trips.", "guests_not_allowed")
        if len(found) > limit:
            raise bad_request(f"A booking may have at most {limit} guests.", "too_many_guests")
        return found

    def _guest_food(self, body: dict) -> tuple[str | None, list[str] | None]:
        """The guest's diet and allergies as given (None when not given), or a 400."""
        diet = allergies = None
        if body.get("guest_diet") is not None:
            diet = body["guest_diet"]
            if not isinstance(diet, str) or diet.strip().lower() not in self.settings.meals.known_diets():
                raise bad_request("That diet is not one the club plans meals for.", "guest_diet_bad")
            diet = diet.strip().lower()
        if body.get("guest_allergies") is not None:
            raw = body["guest_allergies"]
            if not isinstance(raw, list) or any(not isinstance(w, str) for w in raw):
                raise bad_request("The guest's allergies must be a list of words.", "guest_allergies_bad")
            allergies = list(dict.fromkeys(w.strip().lower() for w in raw if w.strip()))
        return diet, allergies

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

    def give_place(self, caller: Caller, trip_id: int, body: dict | None) -> dict:
        with self._work() as places:
            giver = self._who(places, caller)
            trip = self._trip(trip_id)
            self._intend(places, giver, "offered their place to somebody", member=giver, trip=trip)
            if gifts.give(places, trip, giver, body if isinstance(body, dict) else {}):
                self._log_call(places, giver, "offered their place to somebody", member=giver, trip=trip)
            return {}

    def take_place(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            self._intend(places, member, "took a place that was given", member=member, trip=trip)
            reply = gifts.take(places, trip, member)
            self._log_call(places, member, "took a place that was given", member=member, trip=trip)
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
            record = self.record.to_dict()
            return {"exported_at": write_time(places.now), **record}

    def read_log(self, caller: Caller, asked: dict | None = None) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            entries = [{**e, "own": bool(e.get("own", False)), "refused": e.get("refused")} for e in self.record.log]
            if asked and "refused" in asked:
                if asked["refused"] not in ("0", "1"):
                    raise bad_request("The refused filter must be 1 or 0.", "refused_bad")
                entries = [e for e in entries if (e["refused"] is not None) == (asked["refused"] == "1")]
            if asked and "trip_id" in asked:
                text = asked["trip_id"]
                if not text.isascii() or not text.isdigit():
                    raise bad_request("The trip must be given as a number.", "trip_id_bad")
                entries = [e for e in entries if e.get("trip_id") == int(text)]
            return {"log": entries}

    def my_mail(self, caller: Caller, query: dict | None = None) -> dict:
        with self._work() as places:
            me = self._who(places, caller)
            asked = {key: values[0] for key, values in (query or {}).items()}
            trip_id = None
            if "trip_id" in asked:
                text = asked["trip_id"]
                if not text.isascii() or not text.isdigit():
                    raise bad_request("The trip must be given as a number.", "trip_id_bad")
                trip_id = int(text)
            return {"mails": mailbox.of_member(self.record, me.id, asked.get("kind"), trip_id)}

    def mail_again(self, caller: Caller, mail_id: int, body: dict) -> dict:
        with self._work() as places:
            me = self._who(places, caller)
            entry = next((m for m in self.record.mailbox if m["id"] == mail_id and m["member_id"] == me.id), None)
            if entry is None:
                raise not_found("mail")
            letters = [{"to": to, "subject": entry["subject"], "body": entry["body"], "kind": entry["kind"],
                        "reply_to": list(entry.get("reply_to", []))} for to in addresses_for_mail(me)]
            results = self.post.send_all(self.record, letters, places.now, keep=False)
            if any(results):
                entry["sent"] = True
            self._log_call(places, me, "asked for a mail again", member=me)
            return {}

    def mail_failures(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return {"failures": list(self.record.mail_failures)}

    def _log(self, places: TripPlaces, by: Member, action: str, member: Member | None = None,
             trip: Trip | None = None, own: bool = False, refused: str | None = None) -> None:
        """what someone did, to whom and when; `own` when they did it for themselves;
        `refused` is the message they were given when the club said no (409), else null."""
        self.record.log.append({
            "at": write_time(places.now),
            "by": "former member" if by.forgotten else by.email,
            "action": action,
            "member": ("former member" if member.forgotten else member.email) if member else None,
            "trip_id": trip.id if trip else None,
            "own": own,
            "refused": refused,
        })

    def _log_call(self, places: TripPlaces, by: Member, action: str, member: Member | None = None,
                  trip: Trip | None = None) -> None:
        """an entry for a call of Change 31 or later: any caller, `own` when done to themselves."""
        self._log(places, by, action, member=member, trip=trip,
                  own=member is not None and member.id == by.id)

    def _intend(self, places: TripPlaces, by: Member, action: str, member: Member | None = None,
                trip: Trip | None = None, own: bool | None = None) -> None:
        """Say what this call would log; if the club then refuses it with 409, that is what is logged."""
        if own is None:
            own = member is not None and member.id == by.id
        places.intent = (by, action, member, trip, own)

    # ----- shared costs of a trip (see budget.py) ---------------------------------------------------

    def _budget(self, places: TripPlaces) -> TripBudget:
        return TripBudget(self.record, self.rules, places)

    def add_cost(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            by = self._who(places, caller)
            return self._budget(places).add_cost(self._trip(trip_id), by, body)

    def _board_user(self, places: TripPlaces, caller: Caller, trip_id: int) -> tuple[Member, Trip]:
        viewer = self._who(places, caller)
        trip = self._trip(trip_id)
        if not board.may_use(trip, viewer):
            raise Refusal(403, "Only organisers and people booked on this trip can use its notice board.",
                          "not_on_trip")
        return viewer, trip

    def put_on_board(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            writer, trip = self._board_user(places, caller, trip_id)
            body = body if isinstance(body, dict) else {}
            text = board.check_text(body)
            reply_to = board.check_reply_to(trip, body)
            number = board.put_up(self.record, trip, writer, text, reply_to, places.now, places.notices)
            self._log_call(places, writer, "put up a notice on a trip", trip=trip)
            return {"id": number}

    def show_board(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer, trip = self._board_user(places, caller, trip_id)
            return board.view(self.record, trip, viewer)

    def board_tell(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            wanted = body.get("tell") if isinstance(body, dict) else None
            if not isinstance(wanted, bool):
                raise bad_request("tell must be true or false.", "tell_bad")
            self._intend(places, viewer, "asked for notices by mail" if wanted else "stopped asking for notices by mail",
                         member=viewer, trip=trip)
            if trip.booking_of(viewer.id) is None:
                raise Refusal(409, "Only people booked on this trip can ask for its notices by mail.", "not_booked")
            if wanted and viewer.id not in trip.board_tell:
                trip.board_tell.append(viewer.id)
                self._log_call(places, viewer, "asked for notices by mail", member=viewer, trip=trip)
            elif not wanted and viewer.id in trip.board_tell:
                trip.board_tell.remove(viewer.id)
                self._log_call(places, viewer, "stopped asking for notices by mail", member=viewer, trip=trip)
            return {}

    def take_down_notice(self, caller: Caller, trip_id: int, notice_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            notice = board.find(trip, notice_id, shown_only=True)
            if notice is None:
                raise not_found("notice")
            if notice["member_id"] != viewer.id and not viewer.organiser:
                raise Refusal(403, "Only the writer or an organiser can take a notice down.", "not_yours")
            writer = self.record.member(notice["member_id"])
            board.take_down(trip, notice_id)
            self._log_call(places, viewer, "took down a notice", member=writer, trip=trip)
            return {}

    def show_missing(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            if viewer.organiser:
                return {"people": [{"member_id": member.id, "name": member.name, "missing": words}
                                   for member, words in missing.people(places, trip)]}
            if not trip.is_going(viewer.id):
                raise Refusal(403, "Only people going on this trip can see what is missing.", "not_going")
            return {"missing": missing.missing_for(places, trip, viewer)}

    def ask_for_missing(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            by = self._who(places, caller)
            trip = self._trip(trip_id)
            if not (by.organiser or trip.leader_id == by.id):
                raise Refusal(403, "Only organisers and the leader can ask for what is missing.", "not_allowed")
            self._intend(places, by, "asked people for what is missing", trip=trip)
            if not trip.is_open(places.now):
                raise Refusal(409, "This trip is cancelled or has started.", "trip_closed")
            asked = missing.ask(places, trip)
            if asked:
                self._log_call(places, by, "asked people for what is missing", trip=trip)
            return {"asked": asked}

    def make_fund(self, caller: Caller, trip_id: int, body: dict | None) -> dict:
        with self._work() as places:
            by = self._who(places, caller)
            trip = self._trip(trip_id)
            self._intend(places, by, "put a share of the costs in the club fund", trip=trip)
            reply, changed = self._budget(places).make_fund(trip, by, body if isinstance(body, dict) else {})
            if changed:
                self._log_call(places, by, "put a share of the costs in the club fund", trip=trip)
            return reply

    def change_cost(self, caller: Caller, trip_id: int, cost_id: int, body: dict) -> dict:
        with self._work() as places:
            by = self._who(places, caller)
            return self._budget(places).change_cost(self._trip(trip_id), by, cost_id, body)

    def delete_cost(self, caller: Caller, trip_id: int, cost_id: int) -> dict:
        with self._work() as places:
            by = self._who(places, caller)
            return self._budget(places).delete_cost(self._trip(trip_id), by, cost_id)

    def list_costs(self, caller: Caller, trip_id: int, query: dict | None = None) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            return self._budget(places).list_costs(self._trip(trip_id), viewer, query)

    def read_cost_log(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return self._budget(places).change_record(self._trip(trip_id))

    def _deposit_member(self, body: dict, key: str, label: str) -> Member:
        value = body.get(key)
        member = None if isinstance(value, bool) or not isinstance(value, int) else self.record.member(value)
        if member is None:
            raise bad_request(f"The {label} must be the number of a member.", f"{key}_bad")
        return member

    def record_deposit(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            member = self._deposit_member(body, "member_id", "member_id")
            holder = self._deposit_member(body, "held_by", "held_by")
            pence = None
            if body.get("amount") is not None:
                try:
                    pence = parse_amount(body["amount"])
                except BadAmount as problem:
                    raise bad_request(str(problem), "amount_bad")
                if pence < 1:
                    raise bad_request("The amount must be more than nothing.", "amount_bad")
            self._intend(places, organiser, "recorded a deposit", member=member, trip=trip, own=False)
            booking = trip.booking_of(member.id)
            if booking is None:
                raise Refusal(409, "Only people going or waiting on the trip can pay a deposit.", "not_booked")
            if pence is None:
                if trip.deposit_pence is None:
                    raise Refusal(409, "The trip has no deposit, so please give the amount.", "no_deposit")
                pence = trip.deposit_pence * booking.seats
            if self._budget(places).record_deposit(trip, member.id, holder.id, pence):
                self._log(places, organiser, "recorded a deposit", member=member, trip=trip)
            return {"amount_pence": pence}

    def take_deposit_away(self, caller: Caller, trip_id: int, member_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            self._intend(places, organiser, "took a deposit away", member=self.record.member(member_id), trip=trip,
                         own=False)
            self._budget(places).take_deposit_away(trip, member_id)
            self._log(places, organiser, "took a deposit away", member=self.record.member(member_id), trip=trip)
            return {}

    def show_deposits(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            kept = self._budget(places).deposits_of(trip)

            def line(member_id: int) -> dict:
                booking = trip.booking_of(member_id) if trip.is_going(member_id) else None
                due = (trip.deposit_pence or 0) * booking.seats if booking else 0
                return {"due_pence": due, "paid_pence": kept[member_id]["amount_pence"] if member_id in kept else 0,
                        "late": deposit_watch.is_late(places, trip, member_id)}

            if not viewer.organiser:
                if not trip.is_going(viewer.id) and viewer.id not in kept:
                    raise Refusal(403, "Only people going on the trip, or who paid a deposit, can see theirs.",
                                  "not_on_trip")
                return {**line(viewer.id), "deposit_by": trip.deposit_by}
            order = [b.member_id for b in trip.going] + sorted(m for m in kept if not trip.is_going(m))
            rows = []
            for member_id in order:
                member = self.record.member(member_id)
                rows.append({"member_id": member_id, "name": member.name if member else "Former member",
                             **line(member_id), "held_by": kept[member_id]["held_by"] if member_id in kept else None})
            return {"deposits": rows}

    def settlement(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            return self._budget(places).settlement(self._trip(trip_id), viewer)

    def settle_costs(self, caller: Caller, trip_id: int, body: dict | None = None) -> dict:
        body = body or {}
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            pay_by = body.get("pay_by")
            if pay_by is not None:
                pay_by = checks.calendar_date(pay_by)
            if self._budget(places).settle(trip, pay_by):
                self._log(places, organiser, "settled the costs of a trip", trip=trip)
            return {}

    def year_accounts(self, caller: Caller, query: dict | None = None) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            year = history.check_year(query)
            if year is None:
                year = str(places.now.astimezone(self.settings.zone).year)
            return self._budget(places).accounts(year, self.settings.zone)

    def leaders(self, caller: Caller, query: dict | None = None) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            year = history.check_year(query)
            if year is None:
                year = str(places.now.astimezone(self.settings.zone).year)
            return leaders.all_leaders(self.record, places.now, self.settings.zone, year)

    def my_leading(self, caller: Caller, query: dict | None = None) -> dict:
        with self._work() as places:
            me = self._who(places, caller)
            year = history.check_year(query)
            return leaders.mine(self.record, me, places.now, self.settings.zone, year)

    def my_accounts(self, caller: Caller) -> dict:
        with self._work() as places:
            return self._budget(places).my_accounts(self._who(places, caller))

    def mark_paid(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            by = self._who(places, caller)
            self._budget(places).mark_paid(self._trip(trip_id), by, body)
            return {}

    def reopen_costs(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if self._budget(places).reopen(trip):
                self._log(places, organiser, "reopened the costs of a trip", trip=trip)
            return {}
