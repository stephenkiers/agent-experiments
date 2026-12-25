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

from datetime import date, datetime, time, timedelta, timezone

from . import history, notices as tell
from .clock import member_zone, trip_date, trip_date_in
from .notices import Notice
from .records import FIRST_TO_ACCEPT, HELD_FOR_ONE, TOLD_FIRST, Booking, ClubRecord, Guest, Member, Offer, Trip
from .refusals import Refusal, bad_request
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
        self.doer: int | None = None   # the member whose call this is, once known
        self.intent: tuple | None = None   # what the call would log; logged if it is refused with 409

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
        return self._could_accept(trip, member_id) and self.clash_with(trip, member_id) is None

    def _could_accept(self, trip: Trip, member_id: int) -> bool:
        offer = trip.offer
        if not offer or not trip.is_open(self.now) or trip.free_places() < 1:
            return False
        if trip.waiting_position(member_id) is None:
            return False
        if offer.kind == HELD_FOR_ONE:
            return offer.holder == member_id
        return offer.kind == FIRST_TO_ACCEPT and member_id in offer.sent_to

    # ----- signing up --------------------------------------------------------------------------

    def sign_up(self, trip: Trip, member: Member, guests: list[dict] | None, for_someone_else: bool,
                bed: bool | None = None, use_kept: bool = False, by_organiser: bool = False,
                leaving: int | None = None) -> dict:
        """`guests`: [{"name", "diet", "allergies"}], diet and allergies None when not given;
        {"legacy": True} marks a lone guest given the old way, with `guest_name`."""
        guests = guests or []
        self._refuse_if_cancelled(trip)
        named = [g for g in guests if g["name"]]    # the others only change the first guest's food
        if named and self.settings.guest_limit < 1:
            raise bad_request("This club does not take guests on its trips.", "guests_not_allowed")
        if len(named) > self.settings.guest_limit:
            raise bad_request(f"A booking may have at most {self.settings.guest_limit} guests.", "too_many_guests")
        booking = trip.booking_of(member.id)
        if use_kept and not trip.is_going(member.id):
            self._refuse_if_clash(trip, member.id, leaving)
            return self._sign_up_into_kept(trip, member, booking, guests, for_someone_else, bed)
        if booking:
            self._sign_up_again(trip, booking, guests, member, bed)
            return self.booking_reply(trip, member.id)
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to sign up.", "trip_started")
        self._refuse_if_closed_by_hand(trip)
        self._refuse_if_signups_closed(trip, member)
        if not for_someone_else:
            self._refuse_if_not_yet_open(trip, member)
        if not for_someone_else:
            self._refuse_if_away(trip, member)
        self._refuse_if_clash(trip, member.id, leaving)
        self._refuse_if_too_few_walks(trip, member, by_organiser)
        if self.settings.emergency_required and not for_someone_else and not member.emergency:
            raise Refusal(409, "Please give an emergency contact before you sign up for a trip.",
                          "emergency_required")
        booking = Booking(member.id, self._new_guests(guests), bed=bed is not False)
        if booking.seats <= self._places_open_to_newcomers(trip):
            trip.going.append(booking)
        else:
            self._join_waiting_list(trip, booking)
        self.fill_free_places(trip)
        if for_someone_else:
            self._tell_of_booking(trip, member.id)
        return self.booking_reply(trip, member.id)

    def _sign_up_into_kept(self, trip: Trip, member: Member, booking: Booking | None, guests: list[dict],
                           for_someone_else: bool, bed: bool | None) -> dict:
        """An organiser gives someone a kept place: straight onto the trip, ahead of the waiting list."""
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to sign up.", "trip_started")
        self._refuse_if_signups_closed(trip, member)
        if self.settings.emergency_required and not for_someone_else and not member.emergency:
            raise Refusal(409, "Please give an emergency contact before you sign up for a trip.",
                          "emergency_required")
        seats = (booking.seats if booking else 1) + (len(self._split_guests(booking, guests)[1]) if booking
                                                     else len([g for g in guests if g["name"]]))
        if seats > trip.places_kept:
            raise Refusal(409, "Not enough places are kept back for that.", "too_few_kept")
        if booking:
            self._sign_up_again(trip, booking, guests, member, bed, kept=True)
            if booking in trip.waiting:
                trip.waiting.remove(booking)
        else:
            booking = Booking(member.id, self._new_guests(guests), bed=bed is not False)
        trip.going.append(booking)
        trip.places_kept -= booking.seats
        if trip.offer and trip.offer.holder == member.id:
            trip.offer.holder = None
            trip.offer.expires_at = None
        self.fill_free_places(trip)
        if for_someone_else:
            self._tell_of_booking(trip, member.id)
        return self.booking_reply(trip, member.id)

    @staticmethod
    def _new_guests(specs: list[dict]) -> list[Guest]:
        return [Guest(spec["name"], spec.get("diet") or "none", list(spec.get("allergies") or []))
                for spec in specs if spec["name"]]

    def _split_guests(self, booking: Booking, specs: list[dict]) -> tuple[list[tuple[Guest, dict]], list[dict]]:
        """Which given guests are on the booking already (to update) and which are new."""
        updates, adds = [], []
        for spec in specs:
            if not spec["name"]:
                if booking.guests:
                    updates.append((booking.guests[0], spec))
                continue
            known = booking.guest_named(spec["name"])
            if known is not None:
                updates.append((known, spec))
            elif spec.get("legacy") and booking.guests and len(booking.guests) >= self.settings.guest_limit:
                updates.append((booking.guests[0], spec))   # the old way: a lone guest's details, no new guest
            else:
                adds.append(spec)
        return updates, adds

    def _sign_up_again(self, trip: Trip, booking: Booking, guests: list[dict], member: Member,
                       bed: bool | None = None, kept: bool = False) -> None:
        """Signing up twice adds the guests the booking lacks, updates the details of those it has,
        and changes the bed; nobody is removed."""
        changes_bed = bed is not None and bed != booking.bed
        if changes_bed and trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so the bed cannot be changed now.", "trip_started")
        updates, adds = self._split_guests(booking, guests)
        if adds:
            if trip.has_started(self.now):
                raise Refusal(409, "This trip has already started, so a guest cannot join it now.", "trip_started")
            if len(booking.guests) + len(adds) > self.settings.guest_limit:
                raise Refusal(409, f"A booking may have at most {self.settings.guest_limit} guests, "
                              "so your booking is unchanged.", "too_many_guests")
            if booking in trip.going and self._places_open_to_newcomers(trip) < len(adds):
                raise Refusal(409, "There is no free place for everyone you bring on this trip, "
                              "so your booking is unchanged.", "no_place_for_guest")
            if not kept:
                self._refuse_if_closed_by_hand(trip)
            self._refuse_if_signups_closed(trip, member)
        for guest, spec in updates:
            if spec.get("diet") is not None:
                guest.diet = spec["diet"]
            if spec.get("allergies") is not None:
                guest.allergies = list(spec["allergies"])
        booking.guests.extend(self._new_guests(adds))
        if changes_bed:
            booking.bed = bed

    def clash_with(self, trip: Trip, member_id: int, leaving: int | None = None) -> Trip | None:
        """With `one_trip_at_a_time`, a trip the member is going on that shares a day with this one,
        by the member's own calendar. Cancelled trips and trips they only wait for do not count."""
        if not self.settings.one_trip_at_a_time:
            return None
        member = self.record.member(member_id)
        zone = member_zone(member, self.settings.zone)

        def days_of(one: Trip) -> tuple:
            first = trip_date_in(one, zone)
            return first, first + timedelta(days=one.days - 1)

        mine = days_of(trip)
        for other in self.record.trips.values():
            if other.id in (trip.id, leaving) or other.cancelled or not other.is_going(member_id):
                continue
            theirs = days_of(other)
            if theirs[0] <= mine[1] and mine[0] <= theirs[1]:
                return other
        return None

    def away_entry(self, trip: Trip, member_id: int) -> dict | None:
        """The time away of this member that shares a day with the trip, by the member's calendar."""
        member = self.record.member(member_id)
        if member is None or not member.away:
            return None
        first = trip_date(trip, member, self.settings.zone)
        last = first + timedelta(days=trip.days - 1)
        for entry in member.away:
            if entry["from"] <= last.isoformat() and first.isoformat() <= entry["to"]:
                return entry
        return None

    def _refuse_if_away(self, trip: Trip, member: Member) -> None:
        entry = self.away_entry(trip, member.id)
        if entry is not None:
            raise Refusal(409, f"You are away from {entry['from']} to {entry['to']}, which includes this trip, "
                          "so you cannot sign up for it.", "away")

    def _refuse_if_clash(self, trip: Trip, member_id: int, leaving: int | None = None) -> None:
        other = self.clash_with(trip, member_id, leaving)
        if other is not None:
            raise Refusal(409, f"Going on {other.title} already, which is on the same day as {trip.title}, "
                          "so there is no place to be had on both.", "trips_clash")

    def _refuse_if_too_few_walks(self, trip: Trip, member: Member, by_organiser: bool) -> None:
        if by_organiser:
            return
        missing = history.walks_missing(self.record, member, trip, self.now)
        if missing:
            have = trip.needs_trips - missing
            what = "walk" if trip.needs_trips == 1 else "walks"
            raise Refusal(409, f"This trip needs {trip.needs_trips} {what}"
                          + (f" of grade {trip.needs_trips_grade} or harder" if trip.needs_trips_grade else "")
                          + f" and you have done {have}.", "too_few_walks")

    def signup_closes_at(self, trip: Trip, member: Member) -> datetime | None:
        """When sign-ups close for this member: the earlier of the hours rule and the day-before rule."""
        times = []
        hours = self.settings.signup_closes_hours
        if hours > 0:
            times.append(trip.starts_at - timedelta(hours=hours))
        if self.settings.signup_closes_day_before:
            zone = member_zone(member, self.settings.zone)
            trip_day = trip_date_in(trip, zone)
            times.append(datetime.combine(trip_day, time(0, 0), tzinfo=zone).astimezone(timezone.utc))
        return min(times) if times else None

    def _refuse_if_closed_by_hand(self, trip: Trip) -> None:
        if trip.signups_closed:
            why = f": {trip.closed_reason}" if trip.closed_reason else "."
            raise Refusal(409, f"Sign-ups for this trip have been closed{why}", "signups_closed_by_hand")

    def _refuse_if_signups_closed(self, trip: Trip, member: Member) -> None:
        closes = self.signup_closes_at(trip, member)
        if closes is not None and self.now >= closes:
            raise Refusal(409, "Sign-ups for this trip have closed.", "signups_closed")

    def signup_opens_at(self, trip: Trip, member: Member) -> datetime | None:
        """The start of the day the trip opens, where the member is."""
        if trip.opens_on is None:
            return None
        zone = member_zone(member, self.settings.zone)
        return datetime.combine(date.fromisoformat(trip.opens_on), time(0, 0), tzinfo=zone).astimezone(timezone.utc)

    def waiting_to_open(self, trip: Trip, member: Member) -> bool:
        opens = self.signup_opens_at(trip, member)
        return opens is not None and self.now < opens

    def _refuse_if_not_yet_open(self, trip: Trip, member: Member) -> None:
        if self.waiting_to_open(trip, member):
            raise Refusal(409, f"Sign-ups for this trip open on {trip.opens_on}.", "not_open_yet")

    def _places_open_to_newcomers(self, trip: Trip) -> int:
        """Free places belong to the people already waiting, and to any open offer."""
        if trip.waiting or trip.offer:
            return 0
        return trip.free_places()

    def _join_waiting_list(self, trip: Trip, booking: Booking) -> None:
        limit = trip.reserve_limit
        if limit is not None and len(trip.waiting) >= limit:
            raise Refusal(409, "There are no places left and the waiting list for this trip is full."
                          if limit else "There are no places left and this trip has no waiting list.",
                          "waiting_list_full")
        old_position = self.record.old_waiting_positions.pop(_waiting_key(trip, booking.member_id), None)
        booking.since = self.now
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
        was_going = booking in trip.going
        self.release_booking(trip, booking)
        if was_going:
            self._keep_for_a_day(trip, member.id)
        if for_someone_else:
            self.notices.append(Notice(tell.DROPPED, member.id, trip.id))
        return {"status": NONE}

    def _keep_for_a_day(self, trip: Trip, member_id: int) -> None:
        """Their kit, seat, car and duties wait 24 hours, or until 24 hours before the trip if that is sooner."""
        until = min(self.now + timedelta(hours=24), trip.starts_at - timedelta(hours=24))
        if until <= self.now or not self._has_things_kept(trip, member_id):
            return
        trip.kept[member_id] = until

    def _has_things_kept(self, trip: Trip, member_id: int) -> bool:
        return (any(who.get(member_id) for who in trip.kit_taken.values())
                or any(car.driver_id == member_id or car.rider(member_id) for car in trip.cars)
                or any(member_id in duty["done_by"] for duty in trip.duties))

    def release_booking(self, trip: Trip, booking: Booking, alert: bool = True) -> None:
        """Take a booking off the trip and pass on what it frees."""
        was_going = booking in trip.going
        was = self._what_they_had_taken_on(trip, booking.member_id) if was_going else []
        trip.remove_booking(booking)
        if trip.offer and trip.offer.holder == booking.member_id:
            trip.offer.holder = None
            trip.offer.expires_at = None
        self.fill_free_places(trip)
        if was_going and alert:
            self._alert_to_dropout(trip, booking, was)

    def _what_they_had_taken_on(self, trip: Trip, member_id: int) -> list[str]:
        had = []
        if trip.leader_id == member_id:
            had.append("leader")
        plan = self.record.meal_plans.get(trip.id)
        for meal in (plan.meals if plan else []):
            if meal.cook == member_id:
                had.append(f"cook ({meal.name})")
            if meal.shopper == member_id:
                had.append(f"shopper ({meal.name})")
        if any(car.driver_id == member_id for car in trip.cars):
            had.append("driver")
        had += [duty["name"] for duty in trip.duties if member_id in duty["done_by"]]
        return had

    def _alert_to_dropout(self, trip: Trip, booking: Booking, was: list[str]) -> None:
        days = self.settings.dropout_alert_days
        if days is None or trip.cancelled or trip.has_started(self.now):
            return
        zone = self.settings.zone
        day = trip_date_in(trip, zone) - timedelta(days=days)
        if self.now < datetime(day.year, day.month, day.day, tzinfo=zone):
            return
        member = self.record.member(booking.member_id)
        name = member.name if member else "Former member"
        who = f"{name} + {booking.guest_name}" if booking.guest_name else name
        self.notices.append(Notice(tell.DROPOUT_ALERT, None, trip.id, {
            "member_name": name, "who": who, "going": f"{trip.places_taken()} of {trip.places}",
            "waiting": str(len(trip.waiting)), "was": ", ".join(was) or "nothing"}))

    def _remember_waiting_position(self, trip: Trip, member_id: int) -> None:
        position = trip.waiting_position(member_id)

    # ----- accepting an offered place ----------------------------------------------------------

    def accept(self, trip: Trip, member: Member) -> dict:
        if trip.is_going(member.id):
            return {"status": GOING}  # a repeat accept by the winner
        self._refuse_if_cancelled(trip)
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so the place can no longer be taken.", "trip_started")
        if self._could_accept(trip, member.id):
            self._refuse_if_clash(trip, member.id)
        if not self.may_accept(trip, member.id):
            if trip.waiting_position(member.id) is None:
                raise Refusal(409, "You have no place on offer for this trip.", "no_offer")
            raise Refusal(409, "Sorry, that place has already gone to someone else.", "place_gone")
        booking = trip.booking_of(member.id)
        if booking.seats > trip.free_places():
            # not room for everyone: as many guests as fit, in order; the others stay behind
            booking.guests = booking.guests[:max(0, trip.free_places() - 1)]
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
            if self.clash_with(trip, booking.member_id) or self.away_entry(trip, booking.member_id):
                continue   # going on a trip at the same time, or away: the place passes them by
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
                          and not self.clash_with(trip, b.member_id)
                          and not self.away_entry(trip, b.member_id)), None)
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
            if (booking.member_id not in trip.offer.sent_to and not self.clash_with(trip, booking.member_id)
                    and not self.away_entry(trip, booking.member_id)):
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
        trip.kept = {}
        trip.offer = None
        lost = self._give_everything_back(trip)
        trip.freed_on_cancel = sorted(lost)
        for booking in trip.going + trip.waiting:
            line = lost.get(booking.member_id)
            self.notices.append(Notice(tell.CANCELLED, booking.member_id, trip.id,
                                       {"lost_line": f"\n\nNo longer yours: {line}"} if line else {}))

    def _give_everything_back(self, trip: Trip) -> dict[int, str]:
        """Kit, lifts and duties of a cancelled trip are all free; returns what each person had, as text."""
        parts: dict[int, list[str]] = {}
        for item in trip.kit:
            for member_id, count in trip.kit_taken.get(trip.kit_key(item["name"]), {}).items():
                if count:
                    parts.setdefault(member_id, []).append(f"{item['name']} {count}")
        for car in trip.cars:
            parts.setdefault(car.driver_id, []).append("your car")
        for car in trip.cars:
            for rider in car.riders:
                parts.setdefault(rider["member_id"], []).append("a seat in a car")
        for duty in trip.duties:
            for member_id in duty["done_by"]:
                parts.setdefault(member_id, []).append(duty["name"])
            duty["done_by"] = []
        trip.kit_taken = {}
        trip.cars = []
        return {member_id: ", ".join(items) for member_id, items in parts.items()}

    def restore(self, trip: Trip) -> None:
        """A cancelled trip is on again; everyone stays booked as they were, and each is told."""
        if not trip.cancelled:
            return
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it cannot be put back on.", "trip_started")
        trip.cancelled = False
        freed, trip.freed_on_cancel = set(trip.freed_on_cancel), []
        for booking in trip.going + trip.waiting:
            member = self.record.member(booking.member_id)
            again = booking.member_id in freed and member is not None and member.active
            self.notices.append(Notice(tell.REOPENED, booking.member_id, trip.id,
                                       {"again_line": "\n\nPlease take your kit, lift and duties again."}
                                       if again else {}))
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


def _waiting_key(trip: Trip, member_id: int) -> str:
    return f"{trip.id}:{member_id}"
