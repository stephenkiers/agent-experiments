"""The club's rules for places on a trip: signing up, dropping out, the waiting list and offers.

- A free place goes at once to the first waiting booking that fits, so a single may go ahead of a
  pair. Whoever moves up is told.
- If one place is free and only pairs are waiting, it is held for the first pair to claim without
  their guest; unclaimed, it passes to the next.
- In the last hours before the start (`late_window_hours`), a free place is not given: everyone
  waiting is asked, and the first to accept gets it. The others hear it has gone.
- Nobody is ever removed from a trip by the rules.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timedelta, timezone

from . import notices as tell
from .away import away_refusal, is_away, time_away_for
from .clock import member_zone
from .notices import Notice
from .membership import find_member_by_any_address
from .records import (FIRST_TO_ACCEPT, HELD_FOR_ONE, TOLD_FIRST, Booking, Car, ClubRecord, Give, Guest, Member,
                      Offer, Trip, same_name)
from .refusals import Refusal, bad_request
from .settings import ClubSettings
from .trip_days import clash_refusal, clashing_trip
from .walks import walks_done, walks_missing

GOING = "going"
WAITING = "waiting"
OFFERED = "offered"
NONE = "none"
KEPT_FOR = timedelta(hours=24)

# Stands for "closed all along" when the hours setting reaches back further than dates can be written.
LONG_AGO = datetime(1000, 1, 1, tzinfo=timezone.utc)


class TripPlaces:
    """Applies the rules for one moment in time; what people must be told goes on `notices`."""

    def __init__(self, record: ClubRecord, settings: ClubSettings, now: datetime, notices: list[Notice]):
        self.record = record
        self.settings = settings
        self.now = now
        self.notices = notices
        self.actor: int | None = None  # the member whose call this is, once it is known

    # ----- where a member stands -------------------------------------------------------------

    def standing(self, trip: Trip, member_id: int) -> dict:
        """The member's own place: going, waiting (with position), offered, or none."""
        if trip.is_going(member_id):
            return {"status": GOING}
        position = trip.waiting_position(member_id)
        if position is None:
            return {"status": NONE}
        if self.may_accept(trip, member_id):
            return {"status": OFFERED}
        return {"status": WAITING, "position": position}

    def booking_reply(self, trip: Trip, member_id: int) -> dict:
        """The reply to a sign-up: going, or waiting with a position."""
        if trip.is_going(member_id):
            return {"status": GOING}
        position = trip.waiting_position(member_id)
        if position is None:
            return {"status": NONE}
        return {"status": WAITING, "position": position}

    def in_late_window(self, trip: Trip) -> bool:
        window_opens = trip.starts_at - timedelta(hours=self.settings.late_window_hours)
        return window_opens <= self.now < trip.starts_at

    def _clash(self, trip: Trip, member_id: int, leaving: Trip | None = None) -> Trip | None:
        """The trip someone is going on that shares a day with this one, when the club allows one at a time."""
        return clashing_trip(self.record, self.settings, member_id, trip, leaving)

    def _refuse_if_clash(self, trip: Trip, member_id: int, leaving: Trip | None = None) -> None:
        other = self._clash(trip, member_id, leaving)
        if other is not None:
            raise clash_refusal(other)

    def _refuse_if_away(self, trip: Trip, member: Member) -> None:
        """Nobody signs themselves up, or to wait, for a trip that falls in their time away."""
        each = time_away_for(trip, member, self.settings)
        if each is not None:
            raise away_refusal(each)

    def _is_away(self, trip: Trip, member_id: int) -> bool:
        return is_away(trip, self.record.member(member_id), self.settings)

    def may_accept(self, trip: Trip, member_id: int) -> bool:
        return self._offered(trip, member_id) and self._clash(trip, member_id) is None

    def _offered(self, trip: Trip, member_id: int) -> bool:
        """A place is on offer to this member, setting aside any clash with another trip."""
        offer = trip.offer
        if not offer or not trip.is_open(self.now) or trip.free_places() < 1:
            return False
        if trip.waiting_position(member_id) is None:
            return False
        if offer.kind == HELD_FOR_ONE:
            return offer.holder == member_id
        return offer.kind == FIRST_TO_ACCEPT and member_id in offer.sent_to

    # ----- signing up --------------------------------------------------------------------------

    def sign_up(self, trip: Trip, member: Member, guest_name: str | None, for_someone_else: bool,
                guest_diet: str | None = None, guest_allergies: list[str] | None = None, bed: bool | None = None,
                use_kept: bool = False, by_organiser: bool = False, guests: list[dict] | None = None) -> dict:
        """`guests` (each {"name", "diet", "allergies"}, the last two None for as they were) or else the
        single guest of `guest_name`, `guest_diet` and `guest_allergies`."""
        self._refuse_if_cancelled(trip)
        booking = trip.booking_of(member.id)
        new, changes = _plan_guests(booking, guest_name, guest_diet, guest_allergies, guests)
        limit = self.settings.guest_limit
        if (bool(guests) if guests is not None else bool(guest_name)) and limit < 1:
            raise bad_request("This club does not take guests on its trips.", "guests_not_allowed")
        if guests is not None and len(guests) > limit:
            raise bad_request(f"A booking may have at most {limit} guest{'s' if limit != 1 else ''} on this club's "
                              "trips.", "too_many_guests")
        if use_kept and not (booking and booking in trip.going):
            self._sign_up_from_kept(trip, member, booking, new, changes, for_someone_else, bed, by_organiser)
            return self.booking_reply(trip, member.id)
        if booking:
            self._sign_up_again(trip, member, booking, new, bed)
            _apply_guests(booking, new, changes)
            return self.booking_reply(trip, member.id)
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to sign up.", "trip_started")
        self._refuse_if_closed_by_hand(trip)
        self._refuse_if_signups_closed(trip, member)
        if not for_someone_else:
            self._refuse_if_not_open(trip, member)
            self._refuse_if_away(trip, member)
        self._refuse_if_clash(trip, member.id)
        if self.settings.emergency_required and not for_someone_else and not member.emergency:
            raise Refusal(409, "Please give an emergency contact before you sign up for a trip.",
                          "emergency_required")
        self._refuse_if_too_few_walks(trip, member, by_organiser)
        booking = Booking(member.id, bed=bed is not False)
        _apply_guests(booking, new, changes)
        if booking.seats <= self._places_open_to_newcomers(trip):
            trip.going.append(booking)
        elif not self._waiting_list_full(trip):
            self._join_waiting_list(trip, booking)
        elif booking.seats <= self._places_a_newcomer_need_not_wait_for(trip):
            trip.going.append(booking)
        else:
            raise Refusal(409, "The waiting list for this trip is full.", "waiting_list_full")
        self.fill_free_places(trip)
        if for_someone_else:
            self._tell_of_booking(trip, member.id)
        return self.booking_reply(trip, member.id)

    def would_go_at_once(self, trip: Trip, member: Member, by_organiser: bool = False) -> bool:
        """Whether signing up now, alone, would put the member straight onto the trip. Changes nothing."""
        if trip.cancelled or trip.booking_of(member.id) or trip.has_started(self.now):
            return False
        try:
            self._refuse_if_closed_by_hand(trip)
            self._refuse_if_signups_closed(trip, member)
            self._refuse_if_not_open(trip, member)
            self._refuse_if_away(trip, member)
            self._refuse_if_clash(trip, member.id)
            if self.settings.emergency_required and not member.emergency:
                return False
            self._refuse_if_too_few_walks(trip, member, by_organiser)
        except Refusal:
            return False
        if 1 <= self._places_open_to_newcomers(trip):
            return True
        if not self._waiting_list_full(trip):
            return False
        return 1 <= self._places_a_newcomer_need_not_wait_for(trip)

    def _refuse_if_too_few_walks(self, trip: Trip, member: Member, by_organiser: bool) -> None:
        """A new booking needs the walks the trip asks for, unless an organiser makes it."""
        if by_organiser:
            return
        missing = walks_missing(self.record, trip, member.id, self.now)
        if missing > 0:
            have = walks_done(self.record, member.id, self.now, trip.needs_trips_grade)
            raise Refusal(409, f"This trip needs {trip.needs_trips} walks done"
                               + (f" of grade {trip.needs_trips_grade} or harder" if trip.needs_trips_grade else "")
                               + f"; you have {have}.", "too_few_walks")

    def _sign_up_from_kept(self, trip: Trip, member: Member, booking: Booking | None, new: list[dict],
                           changes: list, for_someone_else: bool, bed: bool | None,
                           by_organiser: bool = False) -> None:
        """Put the person straight onto the trip, ahead of the waiting list, in places that were kept.

        Every other refusal still applies, and the kept places are looked at last, so that a refusal
        leaves the booking (if any) exactly as it was.
        """
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to sign up.", "trip_started")
        self._refuse_if_clash(trip, member.id)
        if booking:  # waiting: the same checks as signing up again
            if new:
                self._refuse_if_signups_closed(trip, member)
            seats = booking.seats + len(new)
        else:
            if not for_someone_else:
                self._refuse_if_away(trip, member)
            self._refuse_if_signups_closed(trip, member)
            if self.settings.emergency_required and not for_someone_else and not member.emergency:
                raise Refusal(409, "Please give an emergency contact before you sign up for a trip.",
                              "emergency_required")
            self._refuse_if_too_few_walks(trip, member, by_organiser)
            seats = 1 + len(new)
        if seats > trip.places_kept:
            raise Refusal(409, "There are not enough places kept back for that.", "not_enough_kept")
        if booking:
            self._add_guests(trip, member, booking, new, from_kept=True)
            if bed is not None:
                booking.bed = bed
            trip.waiting.remove(booking)
        else:
            booking = Booking(member.id, bed=bed is not False)
        _apply_guests(booking, new, changes)
        trip.going.append(booking)
        trip.places_kept -= booking.seats
        offer = trip.offer
        if offer and offer.holder == member.id:  # the place held for them is no longer needed
            offer.holder = None
            offer.expires_at = None
        self.fill_free_places(trip)
        if for_someone_else:
            self._tell_of_booking(trip, member.id)

    def _sign_up_again(self, trip: Trip, member: Member, booking: Booking, new: list[dict],
                       bed: bool | None = None) -> None:
        """Signing up twice adds the guests the booking lacks and may change `bed`; otherwise it stays as it is."""
        if bed is not None and trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so the bed cannot be changed now.", "trip_started")
        self._add_guests(trip, member, booking, new)
        if bed is not None and bed != booking.bed:
            booking.bed = bed
            if bed and booking in trip.going:  # from now on as someone who has just come onto the trip
                trip.going.remove(booking)
                trip.going.append(booking)

    def _add_guests(self, trip: Trip, member: Member, booking: Booking, new: list[dict],
                    from_kept: bool = False) -> None:
        """Take the new guests onto the booking, all or (with a refusal, changing nothing) none."""
        if not new:
            return
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so a guest cannot join it now.", "trip_started")
        if not from_kept:  # an organiser using kept places is the one way in
            self._refuse_if_closed_by_hand(trip)
        self._refuse_if_signups_closed(trip, member)  # a late guest would change the final numbers
        limit = self.settings.guest_limit
        if len(booking.guests) + len(new) > limit:
            raise Refusal(409, f"A booking may have at most {limit} guest{'s' if limit != 1 else ''}, so your "
                               "booking is unchanged.", "too_many_guests")
        if booking in trip.going and self._places_open_to_newcomers(trip) < len(new):
            raise Refusal(409, "There is no free place for a guest on this trip, so your booking is unchanged."
                          if len(new) == 1 else
                          "There are not enough free places for your guests on this trip, so your booking is "
                          "unchanged.", "no_place_for_guest")
        for spec in new:
            booking.take_guest(spec["name"], spec.get("diet"), spec.get("allergies"))
        new.clear()

    def signups_close_at(self, trip: Trip, member: Member) -> datetime | None:
        """When sign-ups for this member close, by whichever setting comes first; None if neither is on."""
        lines = [line for line in (self._hours_line(trip), self._day_before_line(trip, member)) if line]
        return min(lines, default=None)

    def _hours_line(self, trip: Trip) -> datetime | None:
        """The last moment `signup_closes_hours` still lets someone sign up."""
        hours = self.settings.signup_closes_hours
        if hours <= 0:
            return None
        # Compared in seconds: a very large setting would overflow a timedelta.
        if hours * 3600 >= (trip.starts_at - LONG_AGO).total_seconds():
            return LONG_AGO
        return trip.starts_at - timedelta(hours=hours)

    def _day_before_line(self, trip: Trip, member: Member) -> datetime | None:
        """Midnight as the trip's date begins, on the member's own calendar (or else the club's)."""
        if not self.settings.signup_closes_day_before:
            return None
        zone = member_zone(member.timezone, self.settings.zone)
        day = trip.starts_at.astimezone(trip.date_zone(zone)).date()
        return datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(timezone.utc)

    def _refuse_if_closed_by_hand(self, trip: Trip) -> None:
        if trip.signups_closed:
            message = "Sign-ups for this trip have been closed."
            if trip.closed_reason:
                message += f" Reason: {trip.closed_reason}"
            raise Refusal(409, message, "signups_closed_by_hand")

    def set_signups_closed(self, trip: Trip, closed: bool, reason: str | None = None) -> None:
        """Shut or open the door by hand. Nobody is mailed and nothing else changes."""
        if not trip.is_open(self.now):
            raise Refusal(409, "This trip is cancelled or has started, so its sign-ups cannot be changed.",
                          "trip_closed")
        if closed:
            trip.signups_closed = True
            if reason is not None:
                trip.closed_reason = reason
        else:
            trip.signups_closed = False
            trip.closed_reason = None

    def _refuse_if_signups_closed(self, trip: Trip, member: Member) -> None:
        day_line = self._day_before_line(trip, member)
        if day_line and self.now >= day_line:  # midnight itself is already the trip's date
            raise Refusal(409, "Sign-ups for this trip closed at the end of the day before it.", "signups_closed")
        hours_line = self._hours_line(trip)
        if hours_line and self.now > hours_line:  # exactly that many hours before is still in time
            raise Refusal(409, "Sign-ups for this trip have closed, as it starts too soon.", "signups_closed")

    def opens_at(self, trip: Trip, member: Member | None) -> datetime | None:
        """When the trip's `opens_on` day begins for this member (their calendar, else the club's)."""
        if trip.opens_on is None:
            return None
        day = date.fromisoformat(trip.opens_on)
        zone = member_zone(member.timezone if member else None, self.settings.zone)
        try:
            return datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(timezone.utc)
        except OverflowError:  # the first day of the calendar, west of Greenwich
            return datetime(day.year, day.month, day.day, tzinfo=timezone.utc)

    def is_open_to(self, trip: Trip, member: Member | None) -> bool:
        moment = self.opens_at(trip, member)
        return moment is None or self.now >= moment

    def _refuse_if_not_open(self, trip: Trip, member: Member) -> None:
        """A newcomer signing up for themselves waits for the day; nobody already booked is touched by it."""
        if not self.is_open_to(trip, member):
            day = date.fromisoformat(trip.opens_on)
            raise Refusal(409, f"Sign-ups for this trip open on {day:%A} {day.day} {day:%B %Y}.",
                          "signups_not_open")

    def _places_open_to_newcomers(self, trip: Trip) -> int:
        """Free places belong to the people already waiting, and to any open offer."""
        if trip.waiting or trip.offer:
            return 0
        return trip.free_places()

    def _waiting_list_full(self, trip: Trip) -> bool:
        return trip.reserve_limit is not None and len(trip.waiting) >= trip.reserve_limit

    def _places_a_newcomer_need_not_wait_for(self, trip: Trip) -> int:
        """Places a newcomer would get at once, without ever waiting: asked when the list is full.

        With nobody waiting, any free place (even if an offer is left open with no one to take it).
        Otherwise what would pass straight to them: nothing in the late window, where places are
        only offered, and not the place being held for a pair.
        """
        if not trip.waiting:
            return trip.free_places()
        if self.in_late_window(trip):
            return 0
        held = trip.offer and trip.offer.kind == HELD_FOR_ONE and trip.offer.holder is not None
        return trip.free_places() - (1 if held else 0)

    def _join_waiting_list(self, trip: Trip, booking: Booking) -> None:
        old_position = self.record.old_waiting_positions.pop(_waiting_key(trip, booking.member_id), None)
        booking.since = self.now
        trip.waiting.append(booking)  # a member who rejoins goes to the back

    def _tell_of_booking(self, trip: Trip, member_id: int) -> None:
        if trip.is_going(member_id):
            self.notices.append(Notice(tell.BOOKED, member_id, trip.id))
        else:
            position = trip.waiting_position(member_id)
            self.notices.append(Notice(tell.PUT_ON_WAITING, member_id, trip.id, {"position": position}))

    # ----- changing to another trip --------------------------------------------------------------

    def transfer(self, trip: Trip, other: Trip, member: Member, for_someone_else: bool,
                 by_organiser: bool = False) -> dict:
        """Move the member's booking (guest and bed with it) from `trip` to `other` in one go.

        Everything that could refuse is looked at before anything is changed, so a refusal leaves
        the booking, and its place in the order, exactly as it was. Nobody is mailed about the
        member's own move here; the office tells the member when an organiser did it.
        """
        booking = trip.booking_of(member.id)
        if booking is None:
            raise Refusal(409, "You have no booking on this trip to change from.", "not_booked")
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can change from it.", "trip_cancelled")
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to change from it.", "trip_started")
        if other.cancelled:
            raise Refusal(409, "The other trip has been cancelled, so nobody can join it.", "trip_cancelled")
        if other.has_started(self.now):
            raise Refusal(409, "The other trip has already started, so it is too late to join it.", "trip_started")
        if other.booking_of(member.id):
            raise Refusal(409, "You already have a booking on the other trip.", "already_booked")
        if booking.guests and self.settings.guest_limit < 1:
            raise Refusal(409, "This club does not take guests on its trips, so the other trip cannot "
                               "have your guest.", "guests_not_allowed")
        self._refuse_if_closed_by_hand(other)
        self._refuse_if_signups_closed(other, member)
        if not for_someone_else:
            self._refuse_if_not_open(other, member)
            self._refuse_if_away(other, member)
        self._refuse_if_clash(other, member.id, leaving=trip)
        if self.settings.emergency_required and not for_someone_else and not member.emergency:
            raise Refusal(409, "Please give an emergency contact before you sign up for a trip.",
                          "emergency_required")
        self._refuse_if_too_few_walks(other, member, by_organiser)
        moved = Booking(member.id, [Guest(g.name, g.diet, list(g.allergies)) for g in booking.guests], booking.bed)
        if moved.seats <= self._places_open_to_newcomers(other):
            where = other.going
        elif not self._waiting_list_full(other):
            where = other.waiting
        elif moved.seats <= self._places_a_newcomer_need_not_wait_for(other):
            where = other.going
        else:
            raise Refusal(409, "The other trip is full and its waiting list is full too.", "waiting_list_full")
        self.release_booking(trip, booking)
        if where is other.going:
            other.going.append(moved)
        else:
            self._join_waiting_list(other, moved)
        self.fill_free_places(other)
        return self.booking_reply(other, member.id)

    # ----- dropping out ------------------------------------------------------------------------

    def drop_out(self, trip: Trip, member: Member, for_someone_else: bool) -> dict:
        booking = trip.booking_of(member.id)
        if not booking:
            return {"status": NONE}
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to drop out.", "trip_started")
        self._remember_waiting_position(trip, member.id)
        self.release_booking(trip, booking, keep=True)
        if for_someone_else:
            self.notices.append(Notice(tell.DROPPED, member.id, trip.id))
        return {"status": NONE}

    def remove_guest(self, trip: Trip, member: Member, for_someone_else: bool, name: str | None = None) -> dict:
        """Take the member's guest (the one called `name`, else all of them) off their booking, which keeps its place in the order, going or waiting.

        What the guest held is let go: kit and car seats beyond one, the guest's food and register
        mark. The place they had is passed on by the usual rules, which may now take in a waiting
        booking that fits. Costs and deposits already charged or recorded stay as they are.
        """
        booking = trip.booking_of(member.id)
        if booking is None:
            raise Refusal(409, "You have no booking on this trip.", "not_booked")
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so a guest cannot be taken off it.", "trip_cancelled")
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so a guest cannot be taken off it.", "trip_started")
        if not booking.guests:
            raise Refusal(409, "This booking has no guest.", "no_guest")
        if name is not None:
            gone = booking.guest_named(name)
            if gone is None:
                raise Refusal(409, f"This booking has no guest called {name.strip()}.", "no_such_guest")
            booking.guests.remove(gone)
            guest_name = gone.name
        else:
            guest_name = booking.guest_name
            booking.leave_guest_behind()
        for item in trip.kit:
            if item.taken.get(member.id, 0) > booking.seats:
                item.taken[member.id] = booking.seats
        for car in trip.cars:
            if car.riders.get(member.id, 0) > booking.seats:
                car.riders[member.id] = booking.seats
        self.fill_free_places(trip)
        self.notices.append(Notice(tell.GUEST_OFF, member.id, trip.id,
                                   {"guest_name": guest_name,
                                    **({} if for_someone_else else {"doer": "You have"})},
                                   by=self.actor))
        return self.booking_reply(trip, member.id)

    def release_booking(self, trip: Trip, booking: Booking, keep: bool = False) -> None:
        """Take a booking off the trip and pass on what it frees.

        With `keep` (somebody dropping out), their kit, seat, car and duties are kept for them for 24
        hours, or until 24 hours before the start if that is sooner; none if that time has come.
        """
        was_going = booking in trip.going
        alert = self._dropout_details(trip, booking) if was_going else None
        until = None
        if keep and was_going and not trip.cancelled:
            until = min(self.now + KEPT_FOR, trip.starts_at - KEPT_FOR)
            if until <= self.now:
                until = None
        trip.remove_booking(booking, until)
        if was_going:
            self.reconcile_cars(trip)
        self.check_leader(trip)
        if trip.offer and trip.offer.holder == booking.member_id:
            trip.offer.holder = None
            trip.offer.expires_at = None
        self.fill_free_places(trip)
        if alert is not None:
            alert["going_line"] = f"{trip.places_taken()} of {trip.places}"
            alert["waiting_line"] = str(len(trip.waiting))
            self.notices.append(Notice(tell.DROPOUT_ALERT, None, trip.id, alert, to_contacts=True))

    def _dropout_details(self, trip: Trip, booking: Booking) -> dict | None:
        """What the contacts are told of someone who stops going, when the club asks to be told now."""
        days = self.settings.dropout_alert_days
        if days is None or trip.cancelled or not trip.is_open(self.now):
            return None
        zone = self.settings.zone
        day = trip.starts_at.astimezone(trip.date_zone(zone)).date() - timedelta(days=days)
        if self.now < datetime(day.year, day.month, day.day, tzinfo=zone):
            return None
        member = self.record.member(booking.member_id)
        if member is None:
            return None
        who = member.shown_name + (f" + {booking.guest_name}" if booking.guest_name else "")
        was = []
        if trip.leader_id == member.id:
            was.append("leader")
        plan = self.record.meal_plans.get(trip.id)
        for meal in (plan.meals if plan else []):
            if meal.cook == member.id:
                was.append(f"cook ({meal.name})")
            if meal.shopper == member.id:
                was.append(f"shopper ({meal.name})")
        if any(car.driver_id == member.id for car in trip.cars):
            was.append("driver")
        was.extend(duty.name for duty in trip.duties if member.id in duty.done_by)
        return {"who": who, "was_line": ", ".join(was) or "nothing", "person": member.shown_name}

    def _remember_waiting_position(self, trip: Trip, member_id: int) -> None:
        position = trip.waiting_position(member_id)

    def put_in_order(self, trip: Trip, member_ids: list[int]) -> None:
        """Put the waiting list in this order. It must name exactly those waiting, each once.

        Nobody is mailed, and an offer already open is left as it is: a place held for someone stays
        held, and those already asked for it are not asked again.
        """
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its waiting list cannot be changed.",
                          "trip_cancelled")
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so its waiting list cannot be changed.",
                          "trip_started")
        by_member = {booking.member_id: booking for booking in trip.waiting}
        if len(member_ids) != len(set(member_ids)) or set(member_ids) != set(by_member):
            raise Refusal(409, "The waiting list has changed. Please look at it again and send the order "
                               "of everyone now waiting, each once.", "waiting_changed")
        trip.waiting = [by_member[member_id] for member_id in member_ids]

    # ----- accepting an offered place ----------------------------------------------------------

    def accept(self, trip: Trip, member: Member) -> dict:
        if trip.is_going(member.id):
            return {"status": GOING}  # a repeat accept by the winner
        self._refuse_if_cancelled(trip)
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so the place can no longer be taken.", "trip_started")
        if trip.offer and trip.free_places() >= 1 and trip.waiting_position(member.id) is not None:
            self._refuse_if_clash(trip, member.id)  # a place is on offer here, but not to someone who clashes
        if not self.may_accept(trip, member.id):
            if trip.waiting_position(member.id) is None:
                raise Refusal(409, "You have no place on offer for this trip.", "no_offer")
            raise Refusal(409, "Sorry, that place has already gone to someone else.", "place_gone")
        booking = trip.booking_of(member.id)
        if booking.seats > trip.free_places():  # as many guests as fit, in the order added, come with the member
            booking.leave_guest_behind(max(0, trip.free_places() - 1))
        trip.waiting.remove(booking)
        trip.going.append(booking)
        if trip.offer.kind == HELD_FOR_ONE or trip.free_places() == 0:
            self._close_offer(trip, winner=member.id)
        return {"status": GOING}

    # ----- giving a place to a friend ------------------------------------------------------------

    def tidy_gives(self, trip: Trip) -> None:
        """Offers end when the trip is cancelled, the giver is no longer going, or the person it was
        made to is going (or has left the club)."""
        if not trip.gives:
            return
        trip.gives = [give for give in trip.gives
                      if not trip.cancelled and trip.is_going(give.giver) and not trip.is_going(give.to)
                      and self._is_active(give.to)]

    def _is_active(self, member_id: int) -> bool:
        member = self.record.member(member_id)
        return member is not None and member.active

    def offered_by(self, trip: Trip, member_id: int) -> Member | None:
        """Whose place this member would take, when they take one: the oldest offer made to them."""
        if not trip.is_open(self.now):
            return None
        for give in trip.gives:
            if give.to == member_id and trip.is_going(give.giver) and not trip.is_going(member_id):
                return self.record.member(give.giver)
        return None

    def give(self, trip: Trip, giver: Member, to: object) -> dict:
        """Offer the giver's own place to another member, or (`to` is None) take the offer back."""
        if to is not None and not isinstance(to, str):
            raise bad_request("Please give the email address of the member to offer your place to, "
                              "or null to take the offer back.", "to_bad")
        target = find_member_by_any_address(self.record, to) if to is not None else None
        if target is not None and target.id == giver.id:
            raise bad_request("That is your own address; please give someone else's.", "to_bad")
        self.tidy_gives(trip)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so a place on it cannot be given.", "trip_cancelled")
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so a place on it cannot be given.", "trip_started")
        if not trip.is_going(giver.id):
            raise Refusal(409, "You are not going on this trip, so you have no place to give.", "not_going")
        current = next((give for give in trip.gives if give.giver == giver.id), None)
        if target is not None and not trip.is_going(target.id):
            if current is not None and current.to == target.id:
                return {}
            trip.gives = [give for give in trip.gives if give.giver != giver.id]
            trip.gives.append(Give(giver.id, target.id))
            self.notices.append(Notice(tell.PLACE_GIVEN, target.id, trip.id, {"person_id": giver.id}))
        else:  # nobody who can take it: any earlier offer is taken back all the same, and nobody is told
            trip.gives = [give for give in trip.gives if give.giver != giver.id]
        return {}

    def take(self, trip: Trip, member: Member) -> dict:
        """Take the oldest place on offer to the member: they go in the giver's stead, without a guest."""
        self.tidy_gives(trip)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so a place on it cannot be taken.", "trip_cancelled")
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so a place on it cannot be taken.", "trip_started")
        offer = next((give for give in trip.gives if give.to == member.id), None)
        if offer is None:
            raise Refusal(409, "You have no place on offer for this trip.", "no_offer")
        # What would refuse them signing up for themselves; but not that the trip is full or its
        # waiting list is, nor that sign-ups have closed, for the place is theirs already.
        self._refuse_if_not_open(trip, member)
        self._refuse_if_away(trip, member)
        self._refuse_if_clash(trip, member.id)
        if self.settings.emergency_required and not member.emergency:
            raise Refusal(409, "Please give an emergency contact before you sign up for a trip.",
                          "emergency_required")
        self._refuse_if_too_few_walks(trip, member, member.organiser)
        giver_id = offer.giver
        old = trip.booking_of(giver_id)
        booking = trip.booking_of(member.id)
        if booking is not None:  # they were waiting: they leave the list, and leave their guest behind
            trip.waiting.remove(booking)
            booking.leave_guest_behind()
        else:
            booking = Booking(member.id)
        trip.going[trip.going.index(old)] = booking
        trip.free_kit_of(giver_id)
        trip.free_duties_of(giver_id)
        self.reconcile_cars(trip)
        self.check_leader(trip)
        if trip.offer and trip.offer.holder == member.id:
            trip.offer.holder = None
            trip.offer.expires_at = None
        self.tidy_gives(trip)
        self.notices.append(Notice(tell.PLACE_TAKEN_OVER, giver_id, trip.id, {"person_id": member.id}))
        self.fill_free_places(trip)  # the giver's guest, if there was one, leaves a place free
        return {"status": GOING}

    # ----- passing on free places --------------------------------------------------------------

    def fill_free_places(self, trip: Trip) -> None:
        """Pass free places to people waiting. Safe to call at any time; repeats do nothing."""
        if not trip.is_open(self.now):
            return
        if trip.offer and trip.free_places() == 0:
            self._close_offer(trip, winner=None)
        offer = trip.offer
        if (offer and offer.kind == HELD_FOR_ONE and offer.holder is not None
                and self._clash(trip, offer.holder)):  # going elsewhere now: the held place passes on
            offer.holder = None
            offer.expires_at = None
        if self.in_late_window(trip):
            self._ask_everyone_waiting(trip)
        else:
            while self._move_up_first_that_fits(trip):
                pass
            self._hold_place_for_a_pair(trip)

    def _move_up_first_that_fits(self, trip: Trip) -> bool:
        free = trip.free_places()
        held_for = trip.offer.holder if trip.offer and trip.offer.kind == HELD_FOR_ONE else None
        for booking in trip.waiting:
            if self._clash(trip, booking.member_id):  # going on a trip that shares a day: passed by
                continue
            if self._is_away(trip, booking.member_id):  # away on those days: passed by, keeping their place
                continue
            room = free if held_for in (None, booking.member_id) else free - 1
            if booking.seats <= room:
                self._move_up(trip, booking)
                return True
        return False

    def _move_up(self, trip: Trip, booking: Booking) -> None:
        trip.waiting.remove(booking)
        trip.going.append(booking)
        self.notices.append(Notice(tell.MOVED_UP, booking.member_id, trip.id))
        offer = trip.offer
        if offer and (offer.holder == booking.member_id or trip.free_places() == 0):
            self._close_offer(trip, winner=booking.member_id)

    def _hold_place_for_a_pair(self, trip: Trip) -> None:
        """One place free and only pairs waiting: hold it for each in turn."""
        if trip.free_places() < 1 or not trip.waiting:
            return
        offer = trip.offer if trip.offer and trip.offer.kind == HELD_FOR_ONE else None
        if offer and offer.holder is not None:
            return
        already_asked = offer.sent_to if offer else []
        next_pair = next((b for b in trip.waiting if b.member_id not in already_asked
                          and not self._clash(trip, b.member_id)
                          and not self._is_away(trip, b.member_id)), None)
        if next_pair is None:
            return
        expires = self.now + timedelta(hours=self.settings.claim_hours)
        trip.offer = Offer(HELD_FOR_ONE, next_pair.member_id, expires, already_asked + [next_pair.member_id])
        self.notices.append(Notice(tell.HELD_OFFER, next_pair.member_id, trip.id, {"until": expires}))

    def let_held_offer_lapse(self, trip: Trip) -> None:
        """The pair holding a place did not claim it in time: it passes on."""
        offer = trip.offer
        if offer and offer.kind == HELD_FOR_ONE and offer.holder is not None and offer.expires_at <= self.now:
            offer.holder = None
            offer.expires_at = None
            self.fill_free_places(trip)

    def _ask_everyone_waiting(self, trip: Trip) -> None:
        """Last hours before the trip: everyone waiting is asked; first to accept gets it."""
        if trip.free_places() < 1 or not trip.waiting:
            return
        free_to_go = [b for b in trip.waiting
                      if not self._clash(trip, b.member_id) and not self._is_away(trip, b.member_id)]
        if not free_to_go:
            return
        if not trip.offer or trip.offer.kind != FIRST_TO_ACCEPT:
            trip.offer = Offer(FIRST_TO_ACCEPT)
        for booking in free_to_go:
            if booking.member_id not in trip.offer.sent_to:
                trip.offer.sent_to.append(booking.member_id)
                self.notices.append(Notice(tell.OPEN_OFFER, booking.member_id, trip.id))

    def _close_offer(self, trip: Trip, winner: int | None) -> None:
        """The offered place has gone: everyone else who was asked and still waits is told."""
        offer = trip.offer
        trip.offer = None
        if offer.kind == TOLD_FIRST:
            return
        for member_id in offer.sent_to:
            if member_id != winner and trip.waiting_position(member_id) is not None:
                self.notices.append(Notice(tell.PLACE_TAKEN, member_id, trip.id))

    # ----- organiser changes to a trip ---------------------------------------------------------

    def change_places(self, trip: Trip, places: int) -> None:
        raised = places > trip.places
        trip.places = places
        self.fill_free_places(trip)

    def cancel(self, trip: Trip) -> None:
        if trip.cancelled:
            return
        trip.cancelled = True
        trip.kept = {}  # nothing is kept on a cancelled trip: it is all free at once
        trip.offer = None
        trip.booked_at_cancel = (deepcopy(trip.going), deepcopy(trip.waiting))
        # Everything people had on the trip is free again, and nothing is remembered of it.
        lost = {booking.member_id: self._lost_on(trip, booking.member_id) for booking in trip.going + trip.waiting}
        trip.kit_at_cancel = None
        trip.freed_at_cancel = [member_id for member_id, things in lost.items() if things]
        for item in trip.kit:
            item.taken = {}
            item.returned = {}
            item.lost = {}
        for duty in trip.duties:
            duty.done_by = []
        trip.cars = []
        for booking in trip.going + trip.waiting:
            things = lost[booking.member_id]
            details = {"lost_line": "No longer yours: " + ", ".join(things) + "\n\n" if things else ""}
            self.notices.append(Notice(tell.CANCELLED, booking.member_id, trip.id, details))

    @staticmethod
    def _lost_on(trip: Trip, member_id: int) -> list[str]:
        """What a member has on the trip, as the cancelled mail says it: kit, then a car or seat, then duties."""
        things = [f"{item.name} {item.taken[member_id]}" for item in trip.kit if item.taken.get(member_id)]
        if any(car.driver_id == member_id for car in trip.cars):
            things.append("your car")
        elif trip.car_of_rider(member_id) is not None:
            things.append("a seat in a car")
        things += [duty.name for duty in trip.duties if member_id in duty.done_by]
        return things

    def restore(self, trip: Trip) -> None:
        """Put a cancelled trip back on, booked as it was when cancelled. Free places are passed on
        afterwards by the usual rules. Anyone who has since left the club stays off."""
        if not trip.cancelled:
            return
        if trip.has_started(self.now):
            raise Refusal(409, "This trip's start time has passed, so it cannot be put back on.", "trip_started")
        # A trip cancelled before this was kept has only its current lists.
        going, waiting = trip.booked_at_cancel or (trip.going, trip.waiting)
        trip.going = [b for b in going if self.record.members[b.member_id].active]
        trip.waiting = [b for b in waiting if self.record.members[b.member_id].active]
        trip.board_tell = [m for m in trip.board_tell if trip.booking_of(m) is not None]
        trip.booked_at_cancel = None
        freed, trip.freed_at_cancel = trip.freed_at_cancel, []
        self._put_kit_back(trip)
        for duty in trip.duties:
            duty.done_by = [m for m in duty.done_by if trip.is_going(m)]
        trip.cancelled = False
        self.reconcile_cars(trip)
        self.check_leader(trip)
        for booking in trip.going + trip.waiting:
            details = {"again_line": "Please take your kit, lift and duties again.\n\n"
                       if booking.member_id in freed else ""}
            self.notices.append(Notice(tell.REOPENED, booking.member_id, trip.id, details))

    def _put_kit_back(self, trip: Trip) -> None:
        """Kit is as it was at cancelling, less what belonged to anyone no longer on the trip."""
        remembered, trip.kit_at_cancel = trip.kit_at_cancel, None
        going = {booking.member_id: booking.seats for booking in trip.going}
        for item in trip.kit:
            taken = remembered.get(item.key, item.taken) if remembered is not None else item.taken
            item.taken = {}
            for member_id, number in taken.items():
                number = min(number, going.get(member_id, 0), item.free)
                if number > 0:
                    item.taken[member_id] = number

    def reconcile_cars(self, trip: Trip) -> None:
        """A driver who is not going takes their car away; a rider who is not going loses their seat.

        Somebody for whom things are kept (`Trip.kept`) is as good as going.
        """
        going = {booking.member_id for booking in trip.going} | set(trip.kept)
        for car in list(trip.cars):
            if car.driver_id not in going:
                self.take_car_away(trip, car)
        for car in trip.cars:
            for member_id in list(car.riders):
                if member_id not in going:
                    del car.riders[member_id]
                    self.tell_driver(trip, car, member_id, "has given up a seat in")

    def take_car_away(self, trip: Trip, car: Car) -> None:
        """Remove the car; each rider is told."""
        trip.cars.remove(car)
        for member_id in car.riders:
            if trip.is_going(member_id):
                self.notices.append(Notice(tell.CAR_GONE, member_id, trip.id,
                                           {"car_from": car.origin, "car_time": car.leaves_at}))

    def tell_driver(self, trip: Trip, car: Car, rider_id: int, action: str) -> None:
        if not trip.is_going(car.driver_id):  # a driver who is only kept for has nobody to tell
            return
        self.notices.append(Notice(tell.CAR_RIDER, car.driver_id, trip.id,
                                   {"rider_id": rider_id, "rider_action": action}))

    def check_leader(self, trip: Trip) -> None:
        """A leader who is no longer going stops leading, and the contacts are told.

        A cancelled trip keeps its leader, who is checked again when it is restored.
        """
        if trip.cancelled or trip.leader_id is None or trip.is_going(trip.leader_id):
            return
        self.notices.append(Notice(tell.LEADER_GONE, None, trip.id, {"person_id": trip.leader_id}, to_contacts=True))
        trip.leader_id = None

    def free_places_of_removed_member(self, member: Member) -> None:
        """a member leaving the club gives up places on trips still to come, without mail."""
        for trip in self.record.trips.values():
            booking = trip.booking_of(member.id)
            if booking and trip.is_open(self.now):
                self.release_booking(trip, booking)
            if member.id in trip.kept:
                self.free_kept(trip, member.id)

    # ----- what is kept for those who dropped out ---------------------------------------------------

    def free_kept(self, trip: Trip, member_id: int) -> None:
        """What is kept for the member is free now; riders and drivers are told as for any car that goes."""
        trip.kept.pop(member_id, None)
        if trip.is_going(member_id):
            return
        trip.free_kit_of(member_id)
        trip.free_duties_of(member_id)
        self.reconcile_cars(trip)

    def settle_kept(self, trip: Trip) -> None:
        """Those for whom things are kept: back on the trip, they have them again, less what is too much
        for their booking; otherwise they are free when the time is over."""
        for member_id, until in list(trip.kept.items()):
            booking = next((b for b in trip.going if b.member_id == member_id), None)
            if booking is not None:
                del trip.kept[member_id]
                for item in trip.kit:
                    if item.taken.get(member_id, 0) > booking.seats:
                        item.taken[member_id] = booking.seats
                for car in trip.cars:
                    if car.riders.get(member_id, 0) > booking.seats:
                        car.riders[member_id] = booking.seats
            elif trip.cancelled or self.now >= until or not trip.has_things(member_id):
                self.free_kept(trip, member_id)

    def _refuse_if_cancelled(self, trip: Trip) -> None:
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can join it.", "trip_cancelled")


def _plan_guests(booking: Booking | None, guest_name: str | None, diet: str | None, allergies: list[str] | None,
                 guests: list[dict] | None) -> tuple[list[dict], list]:
    """(guests to add, [(guest, diet, allergies)] to change) for what a sign-up says; changes nothing.

    With `guests`, those the booking has are changed and the rest are new. With only `guest_name`, a
    booking with a guest takes the food for its first guest and a booking without one gains that guest.
    """
    have = booking.guests if booking else []
    if guests is not None:
        new, changes = [], []
        for spec in guests:
            known = booking.guest_named(spec["name"]) if booking else None
            if known is not None:
                changes.append((known, spec.get("diet"), spec.get("allergies")))
            else:
                new.append(spec)
        return new, changes
    if have:
        return [], [(have[0], diet, allergies)]
    if guest_name:
        return [{"name": guest_name, "diet": diet, "allergies": allergies}], []
    return [], []


def _apply_guests(booking: Booking, new: list[dict], changes: list) -> None:
    """What each guest eats, where given, and the new guests (those not already taken on)."""
    for guest, diet, allergies in changes:
        if diet is not None:
            guest.diet = diet
        if allergies is not None:
            guest.allergies = list(allergies)
    for spec in new:
        booking.take_guest(spec["name"], spec.get("diet"), spec.get("allergies"))


def _waiting_key(trip: Trip, member_id: int) -> str:
    return f"{trip.id}:{member_id}"
