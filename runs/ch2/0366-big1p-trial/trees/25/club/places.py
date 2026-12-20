"""The club's rules for places on a trip: signing up, dropping out, the waiting list and offers.

- A free place goes at once to the first waiting booking that fits, so a single may go ahead of a
  pair. Whoever moves up is told.
- If one place is free and only pairs are waiting, it is held for the first pair to claim without
  their guest; unclaimed, it passes to the next.
- In the last hours before the start (`late_window_hours`), a free place is not given: everyone
  waiting is asked, and the first to accept gets it. The others hear it has gone.
- A trip may limit its waiting list (`reserve_limit`): once that many bookings wait, a sign-up that
  would have to wait is refused. Lowering the limit removes nobody.
- Nobody is ever removed from a trip by the rules.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from . import notices as tell
from .notices import Notice
from .records import FIRST_TO_ACCEPT, HELD_FOR_ONE, TOLD_FIRST, Booking, ClubRecord, Member, Offer, Trip
from .refusals import Refusal, bad_request
from .settings import ClubSettings
from .zones import member_zone

GOING = "going"
WAITING = "waiting"
OFFERED = "offered"
NONE = "none"




class TripPlaces:
    """Applies the rules for one moment in time; what people must be told goes on `notices`."""

    def __init__(self, record: ClubRecord, settings: ClubSettings, now: datetime, notices: list[Notice]):
        self.record = record
        self.settings = settings
        self.now = now
        self.notices = notices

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

    def may_accept(self, trip: Trip, member_id: int) -> bool:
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
                guest_food: dict | None = None) -> dict:
        """`guest_food` holds whichever of `guest_diet` and `guest_allergies` were given."""
        guest_food = guest_food or {}
        self._refuse_if_cancelled(trip)
        if guest_name and self.settings.guest_limit < 1:
            raise bad_request("This club does not take guests on its trips.", "guests_not_allowed")
        booking = trip.booking_of(member.id)
        if booking:
            self._sign_up_again(trip, member, booking, guest_name)
            if booking.guest_name:
                _set_guest_food(booking, guest_food)
            return self.booking_reply(trip, member.id)
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to sign up.", "trip_started")
        self._refuse_if_signups_closed(trip, member)
        booking = Booking(member.id, guest_name)
        if guest_name:
            _set_guest_food(booking, guest_food)
        if booking.seats <= self._places_open_to_newcomers(trip):
            trip.going.append(booking)
        elif not self._waiting_list_full(trip):
            self._join_waiting_list(trip, booking)
        elif not trip.waiting and booking.seats <= trip.free_places():
            trip.offer = None  # left over from people who have all gone: nobody is owed the place
            trip.going.append(booking)
        elif self._would_move_up_at_once(trip, booking):
            self._join_waiting_list(trip, booking)
        else:
            raise Refusal(409, "The waiting list for this trip is full, so you cannot be added to it.",
                          "waiting_list_full")
        self.fill_free_places(trip)
        if for_someone_else:
            self._tell_of_booking(trip, member.id)
        return self.booking_reply(trip, member.id)

    def _sign_up_again(self, trip: Trip, member: Member, booking: Booking, guest_name: str | None) -> None:
        """Signing up twice changes no places, unless it brings a guest the booking lacks."""
        adds_guest = bool(guest_name) and not booking.guest_name
        if not adds_guest:
            return
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so a guest cannot join it now.", "trip_started")
        self._refuse_if_signups_closed(trip, member)  # a guest is one more head in the final numbers
        if booking in trip.going and self._places_open_to_newcomers(trip) < 1:
            raise Refusal(409, "There is no free place for a guest on this trip, so your booking is unchanged.",
                          "no_place_for_guest")
        booking.guest_name = guest_name

    def signups_close_at(self, trip: Trip, member: Member) -> datetime | None:
        """When sign-ups close for this member: the earlier of the two settings, or None if both are off."""
        closings = []
        if self.settings.signup_closes_day_before:
            closings.append(self._end_of_day_before(trip, member))
        hours = self.settings.signup_closes_hours
        if hours > 0:
            try:
                closings.append(trip.starts_at - timedelta(hours=hours))
            except OverflowError:  # more hours than the calendar holds
                closings.append(datetime.min.replace(tzinfo=timezone.utc))
        return min(closings, default=None)

    def _end_of_day_before(self, trip: Trip, member: Member) -> datetime:
        """The midnight that begins the trip's date, both taken in the member's zone."""
        zone = member_zone(member, self.settings)
        try:
            day = trip.starts_at.astimezone(zone).date()
            return datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(timezone.utc)
        except OverflowError:  # a start at the very edge of the calendar
            edge = datetime.min if trip.starts_at.year == 1 else datetime.max
            return edge.replace(tzinfo=timezone.utc)

    def _refuse_if_signups_closed(self, trip: Trip, member: Member) -> None:
        """No new heads from the end of the day before (`signup_closes_day_before`), nor in the
        last hours before the start (`signup_closes_hours`)."""
        if self.settings.signup_closes_day_before and self.now >= self._end_of_day_before(trip, member):
            raise Refusal(409, "Sign-ups for this trip closed at the end of the day before it.", "signups_closed")
        hours = self.settings.signup_closes_hours
        # Compared in hours, so that a very large setting cannot overflow a date.
        if hours > 0 and (trip.starts_at - self.now) / timedelta(hours=1) < hours:
            raise Refusal(409, "Sign-ups for this trip have closed, as it starts soon.", "signups_closed")

    def _places_open_to_newcomers(self, trip: Trip) -> int:
        """Free places belong to the people already waiting, and to any open offer."""
        if trip.waiting or trip.offer:
            return 0
        return trip.free_places()

    def _waiting_list_full(self, trip: Trip) -> bool:
        return trip.reserve_limit is not None and len(trip.waiting) >= trip.reserve_limit

    def _would_move_up_at_once(self, trip: Trip, booking: Booking) -> bool:
        """A newcomer who fits a place nobody ahead can use never really waits."""
        if self.in_late_window(trip):
            return False
        held = 1 if trip.offer and trip.offer.kind == HELD_FOR_ONE and trip.offer.holder is not None else 0
        return booking.seats <= trip.free_places() - held

    def _join_waiting_list(self, trip: Trip, booking: Booking) -> None:
        old_position = self.record.old_waiting_positions.pop(_waiting_key(trip, booking.member_id), None)
        trip.waiting.append(booking)  # a member who rejoins goes to the back

    def _tell_of_booking(self, trip: Trip, member_id: int) -> None:
        if trip.is_going(member_id):
            self.notices.append(Notice(tell.BOOKED, member_id, trip.id))
        else:
            position = trip.waiting_position(member_id)
            self.notices.append(Notice(tell.PUT_ON_WAITING, member_id, trip.id, {"position": position}))

    # ----- dropping out ------------------------------------------------------------------------

    def drop_out(self, trip: Trip, member: Member, for_someone_else: bool) -> dict:
        booking = trip.booking_of(member.id)
        if not booking:
            return {"status": NONE}
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to drop out.", "trip_started")
        self._remember_waiting_position(trip, member.id)
        self.release_booking(trip, booking)
        if for_someone_else:
            self.notices.append(Notice(tell.DROPPED, member.id, trip.id))
        return {"status": NONE}

    def release_booking(self, trip: Trip, booking: Booking) -> None:
        """Take a booking off the trip and pass on what it frees."""
        trip.remove_booking(booking)
        if trip.offer and trip.offer.holder == booking.member_id:
            trip.offer.holder = None
            trip.offer.expires_at = None
        self.fill_free_places(trip)

    def _remember_waiting_position(self, trip: Trip, member_id: int) -> None:
        position = trip.waiting_position(member_id)

    # ----- accepting an offered place ----------------------------------------------------------

    def accept(self, trip: Trip, member: Member) -> dict:
        if trip.is_going(member.id):
            return {"status": GOING}  # a repeat accept by the winner
        self._refuse_if_cancelled(trip)
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so the place can no longer be taken.", "trip_started")
        if not self.may_accept(trip, member.id):
            if trip.waiting_position(member.id) is None:
                raise Refusal(409, "You have no place on offer for this trip.", "no_offer")
            raise Refusal(409, "Sorry, that place has already gone to someone else.", "place_gone")
        booking = trip.booking_of(member.id)
        if booking.seats > trip.free_places():
            booking.guest_name = None  # one place free: the member comes without the guest
            booking.guest_diet, booking.guest_allergies = "none", []
        trip.waiting.remove(booking)
        trip.going.append(booking)
        if trip.offer.kind == HELD_FOR_ONE or trip.free_places() == 0:
            self._close_offer(trip, winner=member.id)
        return {"status": GOING}

    # ----- passing on free places --------------------------------------------------------------

    def fill_free_places(self, trip: Trip) -> None:
        """Pass free places to people waiting. Safe to call at any time; repeats do nothing."""
        if not trip.is_open(self.now):
            return
        if trip.offer and trip.free_places() == 0:
            self._close_offer(trip, winner=None)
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
        next_pair = next((b for b in trip.waiting if b.member_id not in already_asked), None)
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
        if not trip.offer or trip.offer.kind != FIRST_TO_ACCEPT:
            trip.offer = Offer(FIRST_TO_ACCEPT)
        for booking in trip.waiting:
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
        trip.offer = None
        for booking in trip.going + trip.waiting:
            self.notices.append(Notice(tell.CANCELLED, booking.member_id, trip.id))

    def restore(self, trip: Trip) -> None:
        """Put a cancelled trip back on, with its bookings. The caller sees it has not started."""
        trip.cancelled = False
        # Anyone who left the club while it was off gives up their place, as for any trip to come.
        for booking in trip.going + trip.waiting:
            if not self.record.member(booking.member_id).active:
                trip.remove_booking(booking)
        for booking in trip.going + trip.waiting:
            self.notices.append(Notice(tell.REOPENED, booking.member_id, trip.id))
        self.fill_free_places(trip)

    def free_places_of_removed_member(self, member: Member) -> None:
        """a member leaving the club gives up places on trips still to come, without mail."""
        for trip in self.record.trips.values():
            booking = trip.booking_of(member.id)
            if booking and trip.is_open(self.now):
                self.release_booking(trip, booking)

    def _refuse_if_cancelled(self, trip: Trip) -> None:
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can join it.", "trip_cancelled")


def _set_guest_food(booking: Booking, given: dict) -> None:
    booking.guest_diet = given.get("guest_diet", booking.guest_diet)
    booking.guest_allergies = list(given.get("guest_allergies", booking.guest_allergies))


def _waiting_key(trip: Trip, member_id: int) -> str:
    return f"{trip.id}:{member_id}"
