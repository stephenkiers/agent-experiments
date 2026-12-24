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

from datetime import datetime, time, timedelta, timezone

from . import notices as tell
from .notices import Notice
from .records import FIRST_TO_ACCEPT, HELD_FOR_ONE, TOLD_FIRST, Booking, ClubRecord, Member, Offer, Trip
from .records import Refusal, bad_request
from .settings import ClubSettings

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
        offer = trip.offer
        offered = False
        if offer and trip.is_open(self.now) and trip.free_places() >= 1:
            if offer.kind == HELD_FOR_ONE:
                offered = offer.holder == member_id
            else:
                offered = offer.kind == FIRST_TO_ACCEPT and member_id in offer.sent_to
        if offered:
            return {"status": OFFERED}
        return {"status": WAITING, "position": position}

    def organiser_view(self, trip: Trip, member_id: int) -> dict:
        """The reply to a sign-up: going, or waiting with a position."""
        if member_id in [booking.member_id for booking in trip.going]:
            return {"status": GOING}
        position = trip.waiting_position(member_id)
        if position is None:
            return {"status": NONE}
        return {"status": WAITING, "position": position}

    def in_claim_window(self, trip: Trip) -> bool:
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

    def _read_guest_needs(self, diet: object, allergies: object) -> tuple[str | None, list[str] | None]:
        """The guest's diet and allergies as given (None = not given), or a 400 in plain words."""
        if diet is not None:
            known = self.settings.meals.known_diets()
            if not isinstance(diet, str) or diet.strip().lower() not in known:
                raise bad_request("The guest's diet is not one the club plans meals for.")
            diet = diet.strip().lower()
        if allergies is not None:
            if (not isinstance(allergies, list) or any(not isinstance(a, str) for a in allergies)
                    or any(not a.strip() for a in allergies)):
                raise bad_request("The guest's allergies must be a list of words.")
            allergies = list(dict.fromkeys(a.strip().lower() for a in allergies))
        return diet, allergies

    @staticmethod
    def _give_guest_needs(booking: Booking, diet: str | None, allergies: list[str] | None) -> None:
        if not booking.guest_name:
            return
        if diet is not None:
            booking.guest_diet = diet
        if allergies is not None:
            booking.guest_allergies = allergies

    def sign_up(self, trip: Trip, member: Member, guest_name: str | None, for_someone_else: bool,
                guest_diet: object = None, guest_allergies: object = None) -> dict:
        self._refuse_if_cancelled(trip)
        guest_diet, guest_allergies = self._read_guest_needs(guest_diet, guest_allergies)
        if guest_name and self.settings.guest_limit < 1:
            raise Refusal(400, "This club does not take guests on its trips.", "guests_not_allowed")
        booking = trip.booking_of(member.id)
        if booking:
            adds_guest = bool(guest_name) and not booking.guest_name
            if adds_guest:
                if trip.has_started(self.now):
                    raise Refusal(409, "This trip has already started, so a guest cannot join it now.",
                                  "trip_started")
                self._refuse_if_signups_closed(trip)
                if booking in trip.going and self._places_open_to_newcomers(trip) < 1:
                    raise Refusal(409, "There is no free place for a guest on this trip, so your booking is "
                                       "unchanged.", "no_place_for_guest")
                booking.drop_guest()
                booking.guest_name = guest_name
            self._give_guest_needs(booking, guest_diet, guest_allergies)
            return self.organiser_view(trip, member.id)
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to sign up.", "trip_started")
        self._refuse_if_signups_closed(trip)
        booking = Booking(member.id, guest_name)
        self._give_guest_needs(booking, guest_diet, guest_allergies)
        if booking.seats <= self._places_open_to_newcomers(trip):
            trip.going.append(booking)
        else:
            limit = trip.reserve_limit
            if limit is not None and len(trip.waiting) >= limit:
                raise Refusal(409, "The waiting list for this trip is full, so we cannot add you to it."
                              if limit else "This trip is full and has no waiting list.", "waiting_list_full")
            self._join_waiting_list(trip, booking)
        if trip.is_open(self.now):
            if trip.offer and trip.free_places() == 0:
                self._open_offer(trip, winner=None)
            window_opens = trip.starts_at - timedelta(hours=self.settings.late_window_hours)
            if window_opens <= self.now < trip.starts_at:
                if trip.free_places() >= 1 and trip.waiting:
                    if not trip.offer or trip.offer.kind != FIRST_TO_ACCEPT:
                        trip.offer = Offer(FIRST_TO_ACCEPT)
                    for waiting in trip.waiting:
                        if waiting.member_id not in trip.offer.sent_to:
                            trip.offer.sent_to.append(waiting.member_id)
                            self.notices.append(Notice(tell.OPEN_OFFER, waiting.member_id, trip.id))
            elif getattr(self.settings, "strict_waiting_order", False):
                while self._move_up_in_strict_order(trip):
                    pass
            else:
                while self._move_up_first_that_fits(trip):
                    pass
                self._hold_place_for_single(trip)
        if for_someone_else:
            self._tell_of_booking(trip, member.id)
        return self.organiser_view(trip, member.id)

    def signup_closes_at(self, trip: Trip) -> datetime | None:
        """The moment after which a new sign-up is refused for closing reasons, or None."""
        times = []
        hours = self.settings.signup_closes_hours
        if hours > 0:
            times.append(trip.starts_at - timedelta(hours=hours))
        if self.settings.signup_closes_day_before:
            zone = self.settings.zone
            trip_day = trip.starts_at.astimezone(zone).date()
            times.append(datetime.combine(trip_day, time.min, tzinfo=zone).astimezone(timezone.utc))
        return min(times) if times else None

    def _refuse_if_signups_closed(self, trip: Trip) -> None:
        closes = self.signup_closes_at(trip)
        if closes is not None and self.now > closes:
            raise Refusal(409, "Sign-ups for this trip have closed, so it is too late to sign up.",
                          "signups_closed")

    def _sign_up_again(self, trip: Trip, booking: Booking, guest_name: str | None) -> None:
        """Signing up twice changes nothing, unless it brings a guest the booking lacks."""
        adds_guest = bool(guest_name) and not booking.guest_name
        if not adds_guest:
            return
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so a guest cannot join it now.", "trip_started")
        if booking in trip.going and self._places_open_to_newcomers(trip) < 1:
            raise Refusal(409, "There is no free place for a guest on this trip, so your booking is unchanged.",
                          "no_place_for_guest")
        booking.guest_name = guest_name

    def _places_open_to_newcomers(self, trip: Trip) -> int:
        """Free places belong to the people already waiting, and to any open offer."""
        if trip.waiting or trip.offer:
            return 0
        return trip.free_places()

    def _join_waiting_list(self, trip: Trip, booking: Booking) -> None:
        old_position = self.record.old_waiting_positions.pop(_waiting_key(trip, booking.member_id), None)
        if old_position is not None and getattr(self.settings, "keep_waiting_positions", False):
            self._restore_waiting_position(trip, booking, old_position)
            return
        trip.waiting.append(booking)  # a member who rejoins goes to the back

    def _restore_waiting_position(self, trip: Trip, booking: Booking, old_position: int) -> None:
        """A member who left the waiting list and came back within the claim window gets their old
        place back, as long as nobody who joined after them has been offered a place since."""
        if trip.offer and trip.offer.sent_to:
            offered = set(trip.offer.sent_to)
            later = [b.member_id for b in trip.waiting[old_position - 1:]]
            if offered & set(later):
                trip.waiting.append(booking)
                return
        index = max(0, min(old_position - 1, len(trip.waiting)))
        trip.waiting.insert(index, booking)
        for member_id in [b.member_id for b in trip.waiting[index + 1:]]:
            position = trip.waiting_position(member_id)
            self.notices.append(Notice(tell.PUT_ON_WAITING, member_id, trip.id, {"position": position}))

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
        self.notify_waiting_list(trip)

    def _remember_waiting_position(self, trip: Trip, member_id: int) -> None:
        position = trip.waiting_position(member_id)
        if position is not None and getattr(self.settings, "keep_waiting_positions", False):
            self.record.old_waiting_positions[_waiting_key(trip, member_id)] = position
            self._forget_old_positions(trip)

    def _forget_old_positions(self, trip: Trip) -> None:
        """Old positions are only kept for trips still open."""
        for key in list(self.record.old_waiting_positions):
            trip_id = int(key.split(":", 1)[0])
            other = self.record.trips.get(trip_id)
            if other is None or not other.is_open(self.now):
                del self.record.old_waiting_positions[key]

    # ----- accepting an offered place ----------------------------------------------------------

    def accept(self, trip: Trip, member: Member) -> dict:
        if any(b.member_id == member.id for b in trip.going):
            return {"status": GOING}  # a repeat accept by the winner
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can join it.", "trip_cancelled")
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so the place can no longer be taken.", "trip_started")
        offer = trip.offer
        if not offer or not trip.is_open(self.now) or trip.free_places() < 1:
            allowed = False
        elif trip.waiting_position(member.id) is None:
            allowed = False
        elif offer.kind == HELD_FOR_ONE:
            allowed = offer.holder == member.id
        else:
            allowed = offer.kind == FIRST_TO_ACCEPT and member.id in offer.sent_to
        if not allowed:
            if trip.waiting_position(member.id) is None:
                raise Refusal(409, "You have no place on offer for this trip.", "no_offer")
            raise Refusal(409, "Sorry, that place has already gone to someone else.", "place_gone")
        booking = trip.booking_of(member.id)
        if booking.seats > trip.free_places():
            booking.drop_guest()  # one place free: the member comes without the guest
        trip.waiting.remove(booking)
        trip.going.append(booking)
        if trip.offer.kind == HELD_FOR_ONE or trip.free_places() == 0:
            self._open_offer(trip, winner=member.id)
        return {"status": GOING}

    # ----- passing on free places --------------------------------------------------------------

    def notify_waiting_list(self, trip: Trip) -> None:
        """Pass free places to people waiting. Safe to call at any time; repeats do nothing."""
        if not trip.is_open(self.now):
            return
        if trip.offer and trip.free_places() == 0:
            self._open_offer(trip, winner=None)
        if self.in_claim_window(trip):
            self._ask_everyone_waiting(trip)
        elif getattr(self.settings, "strict_waiting_order", False):
            while self._move_up_in_strict_order(trip):
                pass
        else:
            while self._move_up_first_that_fits(trip):
                pass
            self._hold_place_for_single(trip)

    def _move_up_in_strict_order(self, trip: Trip) -> bool:
        """The first booking waiting moves up when it fits; nobody behind it may overtake. A pair
        at the front with one place free gets the place without their guest after `claim_hours`."""
        if not trip.waiting:
            return False
        first = trip.waiting[0]
        free = trip.free_places()
        if first.seats <= free:
            trip.waiting.remove(first)
            trip.going.append(first)
            self.notices.append(Notice(tell.MOVED_UP, first.member_id, trip.id))
            offer = trip.offer
            if offer and (offer.holder == first.member_id or trip.free_places() == 0):
                trip.offer = None
                if offer.kind != TOLD_FIRST:
                    for member_id in offer.sent_to:
                        if member_id != first.member_id and trip.waiting_position(member_id) is not None:
                            self.notices.append(Notice(tell.PLACE_TAKEN, member_id, trip.id))
            return True
        if free == 1 and first.seats == 2:
            offer = trip.offer
            if offer is None or offer.holder != first.member_id:
                expires = self.now + timedelta(hours=self.settings.claim_hours)
                trip.offer = Offer(HELD_FOR_ONE, first.member_id, expires, [first.member_id])
                self.notices.append(Notice(tell.HELD_OFFER, first.member_id, trip.id, {"until": expires}))
        return False

    def _move_up_first_that_fits(self, trip: Trip) -> bool:
        free = trip.free_places()
        held_for = trip.offer.holder if trip.offer and trip.offer.kind == HELD_FOR_ONE else None
        for booking in trip.waiting:
            room = free if held_for in (None, booking.member_id) else free - 1
            if booking.seats <= room:
                trip.waiting.remove(booking)
                trip.going.append(booking)
                self.notices.append(Notice(tell.MOVED_UP, booking.member_id, trip.id))
                offer = trip.offer
                if offer and (offer.holder == booking.member_id or trip.free_places() == 0):
                    trip.offer = None
                    if offer.kind == TOLD_FIRST:
                        return True
                    for member_id in offer.sent_to:
                        if member_id != booking.member_id and trip.waiting_position(member_id) is not None:
                            self.notices.append(Notice(tell.PLACE_TAKEN, member_id, trip.id))
                return True
        return False

    def _move_up(self, trip: Trip, booking: Booking) -> None:
        trip.waiting.remove(booking)
        trip.going.append(booking)
        self.notices.append(Notice(tell.MOVED_UP, booking.member_id, trip.id))
        offer = trip.offer
        if offer and (offer.holder == booking.member_id or trip.free_places() == 0):
            self._open_offer(trip, winner=booking.member_id)

    def _hold_place_for_single(self, trip: Trip) -> None:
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
            if not trip.is_open(self.now):
                return
            if trip.offer and trip.free_places() == 0:
                self._open_offer(trip, winner=None)
            if self.in_claim_window(trip):
                self._ask_everyone_waiting(trip)
            elif getattr(self.settings, "strict_waiting_order", False):
                while self._move_up_in_strict_order(trip):
                    pass
            else:
                while self._move_up_first_that_fits(trip):
                    pass
                self._hold_place_for_single(trip)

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

    def _open_offer(self, trip: Trip, winner: int | None) -> None:
        # Puts the place on offer to the next person waiting and mails them.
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
        if raised and getattr(self.settings, "tell_first_on_raise", False):
            self._tell_first_waiting(trip)
            return
        if trip.is_open(self.now):
            if trip.offer and trip.free_places() == 0:
                self._open_offer(trip, winner=None)
            if self.in_claim_window(trip):
                self._ask_everyone_waiting(trip)
            elif getattr(self.settings, "strict_waiting_order", False):
                while self._move_up_in_strict_order(trip):
                    pass
            else:
                while self._move_up_first_that_fits(trip):
                    pass
                self._hold_place_for_single(trip)

    def _tell_first_waiting(self, trip: Trip) -> None:
        """More places: the first person waiting is told before anyone moves up, and has
        `claim_hours` to say yes. Everyone after them hears once the place is taken."""
        if not trip.waiting or trip.free_places() < 1:
            return
        first = trip.waiting[0]
        if trip.offer and trip.offer.kind == TOLD_FIRST and trip.offer.holder == first.member_id:
            return
        expires = self.now + timedelta(hours=self.settings.claim_hours)
        trip.offer = Offer(TOLD_FIRST, first.member_id, expires, [first.member_id])
        self.notices.append(Notice(tell.PLACE_FREE, first.member_id, trip.id, {"until": expires}))

    def cancel(self, trip: Trip) -> None:
        if trip.cancelled:
            return
        trip.cancelled = True
        trip.offer = None
        for booking in trip.going + trip.waiting:
            self.notices.append(Notice(tell.CANCELLED, booking.member_id, trip.id))

    def free_places_of_removed_member(self, member: Member) -> None:
        """a member leaving the club gives up places on trips still to come, without mail."""
        for trip in self.record.trips.values():
            booking = trip.booking_of(member.id)
            if booking and trip.is_open(self.now):
                self.release_booking(trip, booking)

    def _refuse_if_cancelled(self, trip: Trip) -> None:
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can join it.", "trip_cancelled")


def _waiting_key(trip: Trip, member_id: int) -> str:
    return f"{trip.id}:{member_id}"
