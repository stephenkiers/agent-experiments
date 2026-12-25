"""Places, rooms, meals to watch, and the work that falls due at a set time.

- A free place goes at once to the first waiting booking that fits, so a single may go ahead of a
  pair. Whoever moves up is told.
- If one place is free and only pairs are waiting, it is held for the first pair to claim without
  their guest; unclaimed, it passes to the next.
- In the last hours before the start (`late_window_hours`), a free place is not given: everyone
  waiting is asked, and the first to accept gets it. The others hear it has gone.
- Nobody is ever removed from a trip by the rules.

Rooms: a trip may have a *hut*, which keeps the sorted plan (`assigned`), what each member was last
told (`told`), bunkmate requests, accessible needs, an organiser's pins and groups that must not be
separated. `settle_one` is called after every piece of work and does only what is forced or still undone:

- people already in a room stay there, unless their room is gone or too small, an organiser pins them,
  or someone with an accessible need needs their bed;
- new people are seated one by one in sign-up order: a pinned room first, then a group together,
  then beside a mutual request, then by the fill rule (`cabin_fill`: `in_order` or `spread`);
- nobody is taken off the trip for lack of a bed: they are left unplaced for an organiser to see;
- a booking with a guest needs two beds, in one room;
- precedence, strongest first: a group is never split; an organiser's placement beats an accessible
  need, a request and the fill rule; an accessible need beats a settled plan; a mutual request beats
  the fill rule.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from . import audit, budget, kitback, leaders, missing, parts
from . import meal_words as words
from .audit import Entry
from .clock import club_time_text, date_for, read_time, trip_date, trip_time_text, write_time, zone_of
from .cabin_records import Hut, Room
from .meal_records import TripMeals
from .records import FIRST_TO_ACCEPT, HELD_FOR_ONE, TOLD_FIRST, Booking, ClubRecord, Member, Offer, Trip, new_guest
from .refusals import Refusal
from .settling import show_amount
from .settings import DAY_WORDS, ClubSettings

GOING = "going"
WAITING = "waiting"
OFFERED = "offered"
NONE = "none"

IN_ORDER = "in_order"
SPREAD = "spread"


class DayBook:
    """Applies the rules for one moment in time; what comes of them goes on `rows`."""

    def __init__(self, record: ClubRecord, settings: ClubSettings, now: datetime, rows: list[Entry]):
        self.record = record
        self.settings = settings
        self.now = now
        self.rows = rows
        self.actor: int | None = None   # the member whose call this is, once known
        self.merging = False                          # two members are being made one: no drop-out alert
        self.alerts: list[tuple[Entry, Trip]] = []   # drop-out alerts waiting for their numbers
        self.leaving: int | None = None  # a trip being left in a transfer: it does not count for a clash
        self.timed = 0                  # rows before this one came of the clock, not of the call
        self.intent: dict | None = None  # the log entry this call adds when it is done; kept if it is refused

    # ----- lines ---------------------------------------------------------------------------------

    def summary_line(self, trip: Trip, member_id: int) -> dict:
        for item in trip.going:
            if item.member_id == member_id:
                return {"status": GOING}
        ahead = 0
        for item in trip.waiting:
            ahead += 1
            if item.member_id == member_id:
                break
        else:
            return {"status": NONE}
        if self.has_lapsed(trip, member_id):
            return {"status": OFFERED}
        return {"status": WAITING, "position": ahead}

    def is_archived(self, trip: Trip) -> bool:
        opens = trip.starts_at - timedelta(hours=self.settings.late_window_hours)
        return opens <= self.now < trip.starts_at

    def clash(self, trip: Trip, member_id: int) -> Trip | None:
        """A trip the member is going on that shares a day with this one (by their calendar), when the club
        lets nobody go on two at once."""
        if not self.settings.one_trip_at_a_time:
            return None
        member = self.record.member(member_id)
        if member is None:
            return None
        zone = self.settings.zone
        first = trip_date(trip, member, zone)
        last = first + timedelta(days=trip.days - 1)
        for other in self.record.trips.values():
            if other.id in (trip.id, self.leaving) or other.cancelled or not other.is_going(member_id):
                continue
            begins = trip_date(other, member, zone)
            if begins <= last and first <= begins + timedelta(days=other.days - 1):
                return other
        return None

    def away_for(self, trip: Trip, member_id: int) -> dict | None:
        """The time away of the member that this trip falls in, by their calendar."""
        from .away import meeting
        return meeting(trip, self.record.member(member_id), self.settings.zone)

    def _refuse_if_away(self, trip: Trip, member: Member) -> None:
        found = self.away_for(trip, member.id)
        if found is not None:
            raise Refusal(409, f"You are away from {found['from']} to {found['to']}, and this trip falls in that "
                               "time, so you cannot sign up for it.", "away")

    def _refuse_clash(self, trip: Trip, member: Member) -> None:
        other = self.clash(trip, member.id)
        if other is not None:
            who = "You are" if member.id == self.actor else f"{member.name} is"
            raise Refusal(409, f"{who} already going on {other.title}, which is on at the same time as this trip.",
                          "trip_clash")

    def has_lapsed(self, trip: Trip, member_id: int) -> bool:
        offer = trip.offer
        if not offer or trip.cancelled or self.now >= trip.starts_at:
            return False
        if self.clash(trip, member_id):
            return False
        if trip.places_taken() >= trip.capacity():
            return False
        if not [item for item in trip.waiting if item.member_id == member_id]:
            return False
        if offer.kind == HELD_FOR_ONE:
            return offer.holder == member_id
        return offer.kind == FIRST_TO_ACCEPT and member_id in offer.sent_to

    def signup_closes_at(self, trip: Trip, member: Member | None = None) -> datetime | None:
        """From when a sign-up for this trip is refused for being too late (not for the start itself),
        or None when the club's settings close it at no earlier time."""
        found = []
        hours = self.settings.signup_closes_hours
        if hours > 0:
            found.append(trip.starts_at - timedelta(hours=hours))
        if self.settings.signup_closes_day_before:
            zone = zone_of(member, self.settings.zone)
            day = trip_date(trip, member, self.settings.zone)  # the day before ends as this one begins
            found.append(datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(trip.starts_at.tzinfo))
        return min(found) if found else None

    def signup_opens_at(self, trip: Trip, member: Member | None = None) -> datetime | None:
        """From when a member's sign-up is no longer refused for being too early; None for a trip with no day."""
        if trip.opens_on is None:
            return None
        day = date.fromisoformat(trip.opens_on)
        zone = zone_of(member, self.settings.zone)
        return datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(trip.starts_at.tzinfo)

    def _refuse_if_not_open_yet(self, trip: Trip, member: Member) -> None:
        opens = self.signup_opens_at(trip, member)
        if opens is not None and self.now < opens:
            raise Refusal(409, f"Sign-ups for this trip do not open until {trip.opens_on}.", "signups_not_open")

    def _refuse_if_signups_closed(self, trip: Trip, member: Member) -> None:
        closes = self.signup_closes_at(trip, member)
        if closes is not None and self.now >= closes:
            raise Refusal(409, "Sign-ups for this trip have closed, so it is too late to sign up.",
                          "signups_closed")

    def _refuse_if_closed_by_hand(self, trip: Trip) -> None:
        if trip.signups_closed:
            why = f" ({trip.closed_reason})" if trip.closed_reason else ""
            raise Refusal(409, f"Sign-ups for this trip have been closed by the organisers{why}, "
                               "so nobody new can come on.", "signups_closed")

    # ----- entries -------------------------------------------------------------------------------

    def update_entry(self, trip: Trip, member: Member, guest_name: str | None, other: bool,
                     guest_details: dict | None = None, bed: bool | None = None, use_kept: bool = False,
                     guests: list[dict] | None = None) -> dict:
        if guest_details and "guests" in guest_details:
            guests = guest_details["guests"]
            guest_details = {k: v for k, v in guest_details.items() if k != "guests"}
        found = trip.lookup(member.id)
        if use_kept and not (found and found in trip.going):
            return self._take_kept(trip, member, found, guest_name, other, guest_details, bed, guests)
        if found:
            if bed is not None:
                if trip.has_started(self.now):
                    raise Refusal(409, "This trip has already started, so whether a bed is needed cannot change.",
                                  "trip_started")
                found.bed = bed
            self._merge_entry(trip, found, guest_name, member, guest_details, guests)
            if found in trip.going:
                return {"status": GOING}
            return {"status": WAITING, "position": [b.member_id for b in trip.waiting].index(member.id) + 1}
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to sign up.", "trip_started")
        if not other:
            self._refuse_if_not_open_yet(trip, member)
        self._refuse_if_signups_closed(trip, member)
        self._refuse_if_closed_by_hand(trip)
        if not other:
            self._refuse_if_away(trip, member)
        self._refuse_clash(trip, member)
        added = Booking(member.id, guest_name, bed=True if bed is None else bed)
        if guests:
            added.guests = _merged_guests([], guests)
        elif guest_name:
            _set_guest_details(added, guest_details)
        room = 0
        if not (trip.waiting or trip.offer):
            room = trip.capacity() - trip.places_taken()
        if added.weight <= room:
            trip.going.append(added)
        else:
            if trip.reserve_limit is not None and len(trip.waiting) >= trip.reserve_limit:
                raise Refusal(409, "The waiting list for this trip is full, so there is no place to wait for.",
                              "waiting_list_full")
            self.record.old_waiting_positions.pop(f"{trip.id}:{member.id}", None)
            added.since = self.now
            trip.waiting.append(added)  # a member who rejoins goes to the back
        self.refresh_totals(trip)
        number = None
        if added not in trip.going:
            number = trip.waiting.index(added) + 1
        if other:
            if number is None:
                self.rows.append(Entry(audit.BOOKED, member.id, trip.id))
            else:
                self.rows.append(Entry(audit.PUT_ON_WAITING, member.id, trip.id, {"position": number}))
        return {"status": GOING} if number is None else {"status": WAITING, "position": number}

    def _take_kept(self, trip: Trip, member: Member, found: Booking | None, guest_name: str | None, other: bool,
                   guest_details: dict | None, bed: bool | None, guests: list[dict] | None = None) -> dict:
        """Put someone straight on as going, in places that were kept back."""
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to sign up.", "trip_started")
        self._refuse_if_signups_closed(trip, member)
        self._refuse_clash(trip, member)
        have = list(found.guests) if found else []
        if guests is not None:
            people = _merged_guests(have, guests)
            if len(people) > max(self.settings.guest_limit, 0):
                raise Refusal(409, "That is more guests than the club allows on one booking.", "too_many_guests")
        else:
            people = have or ([new_guest(guest_name)] if guest_name else [])
        size = 1 + len(people)
        if trip.places_kept < size:
            raise Refusal(409, "There are not enough kept places for that.", "not_enough_kept")
        if found is None:
            found = Booking(member.id, bed=True if bed is None else bed)
        else:
            trip.waiting.remove(found)
            if bed is not None:
                found.bed = bed
        found.guests = people
        if guests is None and found.guest_name:
            _set_guest_details(found, guest_details)
        trip.going.append(found)
        trip.places_kept -= size
        if trip.offer and trip.offer.kind == HELD_FOR_ONE and trip.offer.holder == member.id:
            self._tidy_offer(trip, member.id)
        self.refresh_totals(trip)
        if other:
            self.rows.append(Entry(audit.BOOKED, member.id, trip.id))
        return {"status": GOING, "used_kept": True}

    def _merge_entry(self, trip: Trip, found: Booking, guest_name: str | None, member: Member,
                     guest_details: dict | None = None, guests: list[dict] | None = None) -> None:
        """Signing up twice changes nothing, unless it brings a guest the booking lacks or says what the guest eats."""
        if guests is not None:
            have = {one["name"].lower() for one in found.guests}
            fresh = [one for one in guests if one["name"].lower() not in have]
            if fresh:
                if trip.has_started(self.now):
                    raise Refusal(409, "This trip has already started, so a guest cannot join it now.", "trip_started")
                self._refuse_if_signups_closed(trip, member)
                self._refuse_if_closed_by_hand(trip)
                if len(found.guests) + len(fresh) > max(self.settings.guest_limit, 0):
                    raise Refusal(409, "That is more guests than the club allows on one booking.", "too_many_guests")
                if found in trip.going:
                    if trip.waiting or trip.offer or trip.capacity() - trip.places_taken() < len(fresh):
                        raise Refusal(409, "There is not a free place for every new guest on this trip, "
                                           "so your booking is unchanged.", "no_place_for_guest")
            found.guests = _merged_guests(found.guests, guests)
            return
        if found.guest_name:
            _set_guest_details(found, guest_details)
            return
        if not guest_name:
            return
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so a guest cannot join it now.", "trip_started")
        self._refuse_if_signups_closed(trip, member)
        self._refuse_if_closed_by_hand(trip)
        if found in trip.going:
            if trip.waiting or trip.offer or trip.places_taken() >= trip.capacity():
                raise Refusal(409, "There is no free place for a guest on this trip, so your booking is unchanged.",
                              "no_place_for_guest")
        found.guest_name = guest_name
        _set_guest_details(found, guest_details)

    def close_entry(self, trip: Trip, member: Member, other: bool, keep: bool = False) -> dict:
        found = trip.lookup(member.id)
        if not found:
            return {"status": NONE}
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to drop out.", "trip_started")
        self.detach(trip, found, keep=keep)
        if other:
            self.rows.append(Entry(audit.DROPPED, member.id, trip.id))
        return {"status": NONE}

    def remove_guest(self, trip: Trip, member: Member, other: bool, name: str | None = None) -> dict:
        found = trip.lookup(member.id)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its bookings cannot change.", "trip_cancelled")
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so the booking can no longer change.", "trip_started")
        if found is None:
            raise Refusal(409, "There is no booking on this trip to take a guest off.", "not_booked")
        if not found.guest_name:
            raise Refusal(409, "This booking has no guest to take off.", "no_guest")
        if name is None:
            gone = found.guest_name
            found.drop_guest()
        else:
            at = next((i for i, one in enumerate(found.guests) if one["name"].lower() == name.strip().lower()), None)
            if at is None:
                raise Refusal(409, "This booking has no guest of that name.", "no_such_guest")
            gone = found.guests.pop(at)["name"]
        mark = trip.register.get(member.id)
        if mark is not None:
            if not found.guests:
                mark["guest"] = None
            if mark.get("guests_absent"):
                mark["guests_absent"] = [one for one in mark["guests_absent"] if one.lower() != gone.lower()]
            if not found.guests or not mark.get("guests_absent"):
                mark.pop("guests_absent", None)
        self.rows.append(Entry(audit.GUEST_OFF, member.id, trip.id, {"guest": gone}))
        self.refresh_totals(trip)   # the place the guest had goes on like any other that comes free
        if found in trip.going:
            return {"status": GOING}
        return {"status": WAITING, "position": trip.waiting.index(found) + 1}

    def _alert_window(self, trip: Trip) -> bool:
        """Whether a drop-out now is told to the contacts: from midnight `dropout_alert_days` days before the
        trip's date (in the club's time zone) until it starts."""
        days = self.settings.dropout_alert_days
        if days is None or trip.cancelled or self.now >= trip.starts_at:
            return False
        zone = self.settings.zone
        day = trip_date(trip, None, zone) - timedelta(days=days)
        return self.now >= datetime.combine(day, time(0), tzinfo=zone)

    def _was(self, trip: Trip, member_id: int) -> str:
        """What this member had taken on, for the alert."""
        taken = []
        if trip.leader_id == member_id:
            taken.append("leader")
        plan = self.record.meal_plans.get(trip.id)
        meals = sorted(plan.meals if plan else [], key=lambda meal: (meal.date is None, meal.date or ""))
        for meal in meals:
            if meal.cook == member_id:
                taken.append(f"cook ({meal.name})")
            if meal.shopper == member_id:
                taken.append(f"shopper ({meal.name})")
        if any(car["driver_id"] == member_id for car in trip.cars):
            taken.append("driver")
        taken += [duty["name"] for duty in trip.duties if member_id in duty["done_by"]]
        return "Was: " + (", ".join(taken) or "nothing")

    def finish_alerts(self) -> None:
        """Fill in the drop-out alerts once the places that came free have been passed on."""
        pending, self.alerts = self.alerts, []
        for row, trip in pending:
            if trip.cancelled:
                self.rows.remove(row)
                continue
            self.refresh_totals(trip)
            row.details["report"] = "\n".join([row.details.pop("who"),
                                               f"Going: {trip.places_taken()} of {trip.places}",
                                               f"Waiting: {len(trip.waiting)}", row.details.pop("was")])

    def detach(self, trip: Trip, found: Booking, keep: bool = False) -> None:
        if found in trip.going and not self.merging and self._alert_window(trip):
            person = self.record.member(found.member_id)
            name = person.name if person else "Former member"
            row = Entry(audit.DROPOUT_ALERT, None, trip.id,
                        {"person": name, "who": name + (f" + {found.guest_name}" if found.guest_name else ""),
                         "was": self._was(trip, found.member_id)})
            self.rows.append(row)
            self.alerts.append((row, trip))
        was_going = found in trip.going
        trip.strike(found)
        kept = keep and (was_going or found.member_id in trip.kept) and self._keep_for_a_day(trip, found.member_id)
        self._let_go(trip, found, kept=kept)
        self.refresh_totals(trip)

    def _keep_for_a_day(self, trip: Trip, member_id: int) -> bool:
        """Keep what somebody who drops out had taken until 24 hours later, or until 24 hours before the trip,
        whichever is first; false when there is nothing to keep or nothing to wait for."""
        if member_id in trip.kept:
            return True
        holds = (bool(trip.kit_taken.get(member_id)) or any(car["driver_id"] == member_id for car in trip.cars)
                 or trip.car_seat_of(member_id) is not None
                 or any(member_id in duty["done_by"] for duty in trip.duties))
        until = min(self.now + timedelta(hours=24), trip.starts_at - timedelta(hours=24))
        if not holds or until <= self.now:
            return False
        trip.kept[member_id] = write_time(until)
        return True

    def _let_go(self, trip: Trip, found: Booking, kept: bool = False) -> None:
        """What a person had on the trip besides their place goes with it, except what is kept for them."""
        if not kept:
            trip.release_kit(found.member_id)
        trip.answers.pop(found.member_id, None)
        if found.member_id in trip.board_tell:
            trip.board_tell.remove(found.member_id)   # the request ends with the booking
        trip.register.pop(found.member_id, None)
        for duty in trip.duties:
            if not kept and found.member_id in duty["done_by"]:
                duty["done_by"].remove(found.member_id)
        trip.feedback[:] = [one for one in trip.feedback if one["member_id"] != found.member_id]
        if trip.leader_id == found.member_id:
            trip.leader_id = None
            gone = self.record.member(found.member_id)
            self.rows.append(Entry(audit.LEADER_GONE, None, trip.id, {"person": gone.name if gone else "A member"}))
        if trip.offer and trip.offer.holder == found.member_id:
            trip.offer.holder = None
            trip.offer.expires_at = None

    def confirm(self, trip: Trip, member: Member) -> dict:
        if any(item.member_id == member.id for item in trip.going):
            return {"status": GOING}  # a repeat accept by the winner
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can join it.", "trip_cancelled")
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so the place can no longer be taken.", "trip_started")
        found = next((item for item in trip.waiting if item.member_id == member.id), None)
        if found is not None and trip.offer:
            self._refuse_clash(trip, member)
        if not self.has_lapsed(trip, member.id):
            if found is None:
                raise Refusal(409, "You have no place on offer for this trip.", "no_offer")
            raise Refusal(409, "Sorry, that place has already gone to someone else.", "place_gone")
        left = trip.capacity() - trip.places_taken()
        if found.guests and left < found.weight:
            found.guests = found.guests[:max(left - 1, 0)]  # as many guests as fit, in the order they were added
        trip.waiting.remove(found)
        trip.going.append(found)
        if trip.offer.kind == HELD_FOR_ONE or left <= found.weight:
            self._tidy_offer(trip, member.id)
        return {"status": GOING}

    # ----- totals --------------------------------------------------------------------------------

    def refresh_totals(self, trip: Trip) -> None:
        """Safe to call at any time; repeats do nothing."""
        if not trip.is_open(self.now):
            return
        if trip.offer and trip.balance() == 0:
            self._tidy_offer(trip, None)
        held = trip.offer.holder if trip.offer and trip.offer.kind == HELD_FOR_ONE else None
        if held is not None and self.clash(trip, held):
            trip.offer.holder = None   # the holder is going on a clashing trip: the place passes on
            trip.offer.expires_at = None
        if self.is_archived(trip):
            self._sync_waiting(trip)
        else:
            while self._archive_next(trip):
                pass
            self._round_off(trip)

    def _archive_next(self, trip: Trip) -> bool:
        spare = max(trip.capacity() - trip.places_taken(), 0)
        held_for = trip.offer.holder if trip.offer and trip.offer.kind == HELD_FOR_ONE else None
        for item in trip.waiting:
            size = item.weight
            if self.clash(trip, item.member_id):
                continue   # going on a trip that clashes: passed by
            if held_for != item.member_id and self.away_for(trip, item.member_id):
                continue   # away then: passed by, but keeps the place in line
            if size > (spare if held_for in (None, item.member_id) else spare - 1):
                continue
            trip.waiting.remove(item)
            trip.going.append(item)
            self.rows.append(Entry(audit.MOVED_UP, item.member_id, trip.id))
            if trip.offer and (trip.offer.holder == item.member_id or spare == size):
                self._tidy_offer(trip, item.member_id)
            return True
        return False

    def _round_off(self, trip: Trip) -> None:
        if trip.balance() < 1 or not trip.waiting:
            return
        offer = trip.offer if trip.offer and trip.offer.kind == HELD_FOR_ONE else None
        if offer and offer.holder is not None:
            return
        asked = offer.sent_to if offer else []
        chosen = None
        for item in trip.waiting:
            if (item.member_id not in asked and not self.clash(trip, item.member_id)
                    and not self.away_for(trip, item.member_id)):
                chosen = item.member_id
                break
        if chosen is None:
            return
        expires = self.now + timedelta(hours=self.settings.claim_hours)
        trip.offer = Offer(HELD_FOR_ONE, chosen, expires, asked + [chosen])
        self.rows.append(Entry(audit.HELD_OFFER, chosen, trip.id, {"until": expires}))

    def rotate(self, trip: Trip) -> None:
        offer = trip.offer
        if offer and offer.kind == HELD_FOR_ONE and offer.holder is not None and offer.expires_at <= self.now:
            offer.holder = None
            offer.expires_at = None
            self.refresh_totals(trip)

    def _sync_waiting(self, trip: Trip) -> None:
        if not trip.waiting or trip.places_taken() >= trip.capacity():
            return
        if not trip.offer or trip.offer.kind != FIRST_TO_ACCEPT:
            trip.offer = Offer(FIRST_TO_ACCEPT)
        for item in trip.waiting:
            if (item.member_id not in trip.offer.sent_to and not self.clash(trip, item.member_id)
                    and not self.away_for(trip, item.member_id)):
                trip.offer.sent_to.append(item.member_id)
                self.rows.append(Entry(audit.OPEN_OFFER, item.member_id, trip.id))

    def _tidy_offer(self, trip: Trip, winner: int | None) -> None:
        offer = trip.offer
        trip.offer = None
        if offer.kind == TOLD_FIRST:
            return
        still = {item.member_id for item in trip.waiting}
        for member_id in offer.sent_to:
            if member_id != winner and member_id in still:
                self.rows.append(Entry(audit.PLACE_TAKEN, member_id, trip.id))

    # ----- changes to a trip ---------------------------------------------------------------------

    def set_label(self, trip: Trip, places: int) -> None:
        trip.places = places
        self.refresh_totals(trip)

    def set_kept(self, trip: Trip, kept: int) -> None:
        trip.places_kept = kept
        self.refresh_totals(trip)

    def lock(self, trip: Trip) -> None:
        if trip.cancelled:
            return
        trip.cancelled = True
        trip.offer = None
        trip.gifts = []
        freed = self._give_back(trip)
        trip.kept.clear()
        trip.gave_back = list(freed)
        for item in trip.going + trip.waiting:
            self.rows.append(Entry(audit.CANCELLED, item.member_id, trip.id,
                                   {"freed": freed[item.member_id]} if item.member_id in freed else {}))

    @staticmethod
    def _give_back(trip: Trip) -> dict[int, str]:
        """Free the kit, lifts and duties people had on the trip; says what each person no longer has."""
        drivers = {car["driver_id"] for car in trip.cars}
        riders = {rider["member_id"] for car in trip.cars for rider in car["riders"]}
        people = set(trip.kit_taken) | drivers | riders
        for duty in trip.duties:
            people |= set(duty["done_by"])
        freed = {}
        for member_id in sorted(people):
            parts = []
            taken = trip.kit_taken.get(member_id, {})
            for item in trip.kit:
                if taken.get(trip.kit_key(item["name"]), 0):
                    parts.append(f"{item['name']} {taken[trip.kit_key(item['name'])]}")
            if member_id in drivers:
                parts.append("your car")
            elif member_id in riders:
                parts.append("a seat in a car")
            parts += [duty["name"] for duty in trip.duties if member_id in duty["done_by"]]
            if parts:
                freed[member_id] = ", ".join(parts)
        trip.kit_taken.clear()
        trip.cars.clear()
        for duty in trip.duties:
            duty["done_by"] = []
        return freed

    def unlock(self, trip: Trip) -> None:
        if not trip.cancelled:
            return
        trip.cancelled = False
        for item in trip.going + trip.waiting:
            self.rows.append(Entry(audit.REOPENED, item.member_id, trip.id,
                                   {"take_back": True} if item.member_id in trip.gave_back else {}))
        trip.gave_back = []

    def purge(self, member: Member) -> None:
        for trip in self.record.trips.values():
            found = None
            for item in trip.going + trip.waiting:
                if item.member_id == member.id:
                    found = item
                    break
            if found and not trip.cancelled and self.now < trip.starts_at:
                self.detach(trip, found)

    # ----- the people on a trip --------------------------------------------------------------------

    def people_going(self, trip: Trip) -> list[Member]:
        """The members with a place, in the order they signed up. Reminders, offers and the lists on
        `GET /trips/{id}` start from this list."""
        people = []
        for booking in trip.going:
            member = self.record.member(booking.member_id)
            if member is not None and member.active:
                people.append(member)
        return people

    def people_waiting(self, trip: Trip) -> list[tuple[int, Member]]:
        """(position, member) for everyone waiting; the position is the one shown to the member."""
        return [(trip.waiting_position(booking.member_id), self.record.member(booking.member_id))
                for booking in trip.waiting if self.record.member(booking.member_id)]

    def tell_people(self, trip: Trip, kind: str, waiting_too: bool = True) -> None:
        """Everyone going hears of a change to the trip, and everyone waiting unless told otherwise."""
        people = self.people_going(trip)
        if waiting_too:
            people = people + [member for _, member in self.people_waiting(trip)]
        for member in people:
            self.rows.append(Entry(kind, member.id, trip.id))


# ----- rooms --------------------------------------------------------------------------------------

def hut_of(trip: Trip) -> Hut:
    if trip.hut is None:
        trip.hut = Hut()
    return trip.hut


def close_accounts(record: ClubRecord, settings: ClubSettings, now: datetime) -> list[Entry]:
    rows: list[Entry] = []
    for trip in record.trips.values():
        if trip.hut is not None and trip.is_open(now):
            rows.extend(settle_one(trip, record, settings))
    return rows


def settle_one(trip: Trip, record: ClubRecord, settings: ClubSettings) -> list[Entry]:
    hut = trip.hut
    going, order, sizes = [], {}, {}
    nobed = set()
    for spot, item in enumerate(trip.going):
        if not item.bed:
            nobed.add(item.member_id)  # as far as the rooms go, these people are not on the trip
            continue
        going.append(item.member_id)
        order[item.member_id] = spot
        sizes[item.member_id] = item.weight
    hut.seats = sizes
    hut.nobed = nobed
    names = {room.name for room in hut.rooms}
    hut.assigned = {m: room for m, room in hut.assigned.items() if m in order and room in names}
    hut.pins = {m: room for m, room in hut.pins.items() if m in order and room in names}
    _trim_full_rooms(hut, order)
    _seat_pins(hut, order)
    _seat_accessible_needs(hut, order)
    _seat_the_rest(hut, record, settings, going, order)
    if hut.held:
        return []  # nobody is told, and nothing is marked as told, until the plan is released
    rows = _print_labels(hut, record, settings, trip, going, order)
    if settings.no_bed_alert and hut.rooms:
        rows.extend(_no_bed_rows(hut, record, trip, going))
    return rows


def _no_bed_rows(hut: Hut, record: ClubRecord, trip: Trip, going: list[int]) -> list[Entry]:
    """One alert per person left without a bed; they are reported again only after getting a bed and losing it."""
    without = [m for m in going if m not in hut.assigned]
    new = [m for m in without if m not in hut.bedless]
    hut.bedless = without
    return [Entry(audit.NO_BED, None, trip.id, {"person": record.member(m).name}) for m in new if record.member(m)]


def _need(hut: Hut, members: list[int]) -> int:
    return sum(hut.seats.get(m, 1) for m in members)


def _free(hut: Hut, room: Room, order: dict[int, int]) -> int:
    return room.beds - _need(hut, hut.occupants(room.name, order))


def _trim_full_rooms(hut: Hut, order: dict[int, int]) -> None:
    """A room that lost beds sends away its latest arrivals, unpinned first."""
    for room in hut.rooms:
        people = hut.occupants(room.name, order)
        while _need(hut, people) > room.beds:
            unpinned = [m for m in people if m not in hut.pins]
            leaving = (unpinned or people)[-1]
            del hut.assigned[leaving]
            hut.pins.pop(leaving, None)
            people.remove(leaving)


def _seat_pins(hut: Hut, order: dict[int, int]) -> None:
    for member_id, name in list(hut.pins.items()):
        if hut.assigned.get(member_id) != name:
            room = hut.room(name)
            if room is not None and _free(hut, room, order) >= hut.seats.get(member_id, 1):
                hut.assigned[member_id] = name
            else:
                del hut.pins[member_id]
                continue
        for mate in _group_of(hut, member_id):  # a pin takes the whole group with it
            if mate != member_id and hut.assigned.get(mate) not in (None, name) and mate not in hut.pins:
                del hut.assigned[mate]


def _seat_accessible_needs(hut: Hut, order: dict[int, int]) -> None:
    """Someone who needs an accessible room gets one, even if that moves someone who does not."""
    accessible = [room for room in hut.rooms if room.accessible]
    for member_id in sorted((m for m in hut.needs if m in order), key=order.get):
        current = hut.room(hut.assigned.get(member_id, ""))
        if member_id in hut.pins or (current is not None and current.accessible):
            continue
        wanted = hut.seats.get(member_id, 1)
        target = next((room for room in accessible if _free(hut, room, order) >= wanted), None)
        if target is None:
            target = next((room for room in accessible
                           if _free(hut, room, order) + _need(hut, _movable(hut, room, order)) >= wanted), None)
            if target is None:
                continue
            while _free(hut, target, order) < wanted:
                del hut.assigned[_movable(hut, target, order)[-1]]
        hut.assigned[member_id] = target.name


def _movable(hut: Hut, room: Room, order: dict[int, int]) -> list[int]:
    return [m for m in hut.occupants(room.name, order) if m not in hut.needs and m not in hut.pins]


def _seat_the_rest(hut: Hut, record: ClubRecord, settings: ClubSettings, going: list[int],
                   order: dict[int, int]) -> None:
    for member_id in going:
        if member_id in hut.assigned:
            continue
        group = _group_of(hut, member_id)
        if group:
            _seat_group(hut, group, settings, order)
        else:
            _seat_one_or_pair(hut, record, settings, member_id, order)


def _group_of(hut: Hut, member_id: int) -> list[int]:
    for group in hut.groups:
        if member_id in group:
            return group
    return []


def _seat_group(hut: Hut, group: list[int], settings: ClubSettings, order: dict[int, int]) -> None:
    here = sorted((m for m in group if m in order), key=order.get)
    unseated = [m for m in here if m not in hut.assigned]
    seated_rooms = [hut.assigned[m] for m in here if m in hut.assigned]
    if len(here) + len([m for m in group if m in hut.nobed]) < len(group) and not seated_rooms:
        return  # a group gets its beds together, once everyone in it is going
    accessible_only = any(m in hut.needs for m in here)
    candidates = _rooms_with_space(hut, _need(hut, unseated), accessible_only, order)
    if seated_rooms:
        candidates = [room for room in candidates if room.name == seated_rooms[0]]
    room = _choose(hut, candidates, settings, order)
    if room is not None:  # never split a group: no room for all of them means none of them is seated
        for member_id in unseated:
            hut.assigned[member_id] = room.name


def _seat_one_or_pair(hut: Hut, record: ClubRecord, settings: ClubSettings, member_id: int,
                      order: dict[int, int]) -> None:
    partners = _mutual_partners(hut, record, member_id, order)
    seated = [p for p in partners if p in hut.assigned]
    free_partner = next((p for p in partners if p not in hut.assigned and not _group_of(hut, p)), None)
    needs = member_id in hut.needs
    if seated:
        beside = [room for room in _rooms_with_space(hut, _need(hut, [member_id]), needs, order)
                  if room.name == hut.assigned[seated[0]]]
        if beside:
            hut.assigned[member_id] = beside[0].name
            return
    if free_partner is not None:
        wants_access = needs or free_partner in hut.needs
        room = _choose(hut, _rooms_with_space(hut, _need(hut, [member_id, free_partner]), wants_access, order),
                       settings, order)
        if room is not None:
            hut.assigned[member_id] = hut.assigned[free_partner] = room.name
            return
    room = _choose(hut, _rooms_with_space(hut, _need(hut, [member_id]), needs, order), settings, order)
    if room is not None:
        hut.assigned[member_id] = room.name


def _mutual_partners(hut: Hut, record: ClubRecord, member_id: int, order: dict[int, int]) -> list[int]:
    by_email = {m.email.lower(): m.id for m in record.members.values()}
    own = record.member(member_id)
    found = []
    for email in hut.requests.get(member_id, []):
        other = by_email.get(email)
        if other is None or other == member_id or other not in order or not own:
            continue
        if own.email.lower() in hut.requests.get(other, []):
            found.append(other)
    return sorted(found, key=order.get)


def _rooms_with_space(hut: Hut, beds: int, accessible_only: bool, order: dict[int, int]) -> list[Room]:
    return [room for room in hut.rooms
            if _free(hut, room, order) >= beds and (room.accessible or not accessible_only)]


def _choose(hut: Hut, candidates: list[Room], settings: ClubSettings, order: dict[int, int]) -> Room | None:
    if not candidates:
        return None
    if settings.cabin_fill == SPREAD:
        return max(candidates, key=lambda room: _free(hut, room, order))  # first of the emptiest
    return candidates[0]


def _print_labels(hut: Hut, record: ClubRecord, settings: ClubSettings, trip: Trip, going: list[int],
                  order: dict[int, int]) -> list[Entry]:
    rows = []
    for member_id in going:
        room = hut.assigned.get(member_id)
        if room is None:
            hut.told.pop(member_id, None)
            continue
        if hut.told.get(member_id) == room:
            continue
        kind = audit.ROOM_MOVED if member_id in hut.told else audit.ROOM_TOLD
        hut.told[member_id] = room
        tags = []
        for m in hut.occupants(room, order):
            if m == member_id or not record.member(m):
                continue
            tags.append(record.member(m).short_name)
        rows.append(Entry(kind, member_id, trip.id, {
            "room": room,
            "mates": " and ".join(tags) if tags else "nobody else yet",
            "signed": _footer(record, settings, trip)}))
    for member_id in [m for m in hut.told if m not in order]:
        del hut.told[member_id]
    return rows


def _footer(record: ClubRecord, settings: ClubSettings, trip: Trip) -> str:
    line = None
    for member_id in trip.contacts:
        person = record.members.get(member_id)
        if person is None or not person.active:
            continue
        if not person.organiser:
            continue
        line = person.name if line is None else f"{line} and {person.name}"
    if line is None:
        return settings.club_name
    return line


# ----- meals --------------------------------------------------------------------------------------

def _sweep_kit(trip: Trip, book: DayBook) -> None:
    """Kit goes back when its holder is not going or has left the club; a guest's share goes with the guest."""
    weights = {item.member_id: item.weight for item in trip.going}
    for member_id in list(trip.kit_taken):
        person = book.record.member(member_id)
        if member_id in trip.kept and member_id not in weights:
            continue   # kept for somebody who dropped out
        if member_id not in weights or person is None or not person.active:
            trip.release_kit(member_id)
            continue
        trip.kit_taken[member_id] = {key: min(count, weights[member_id])
                                     for key, count in trip.kit_taken[member_id].items()}


def _tell_watchers(trip: Trip, book: DayBook) -> None:
    """Whoever asked is told once when sign-ups open for them; a booking, or leaving the club, ends the request."""
    for member_id in list(trip.watchers):
        person = book.record.member(member_id)
        if person is None or not person.active or trip.lookup(member_id) is not None:
            trip.watchers.remove(member_id)
            continue
        opens = book.signup_opens_at(trip, person)
        if opens is None or book.now >= opens:
            trip.watchers.remove(member_id)
            book.rows.append(Entry(audit.SIGNUPS_OPEN, member_id, trip.id))


def _sweep_duties(trip: Trip, book: DayBook) -> None:
    """Duties go back when their holder is not going or has left the club."""
    for duty in trip.duties:
        duty["done_by"] = [m for m in duty["done_by"]
                           if (trip.is_going(m) or m in trip.kept) and (book.record.member(m) is not None and book.record.member(m).active)]


def _sweep_answers(trip: Trip) -> None:
    from .questions import sweep as sweep_answers
    sweep_answers(trip)


def _sweep_gifts(trip: Trip, book: DayBook) -> None:
    """An offered place is off when the giver is no longer going, or the person it was offered to is."""
    going = {item.member_id for item in trip.going}
    keep = []
    for one in trip.gifts:
        person = book.record.member(one["to"])
        if one["giver"] in going and one["to"] not in going and person is not None and person.active:
            keep.append(one)
    trip.gifts[:] = keep


def _sweep_cars(trip: Trip, book: DayBook) -> None:
    """A driver who stops going takes the car away; a rider who stops going gives the seat up."""
    going = {item.member_id: item for item in trip.going}
    held = set(going) | set(trip.kept)
    for car in list(trip.cars):
        driver = book.record.member(car["driver_id"])
        if car["driver_id"] not in held or driver is None or not driver.active:
            trip.cars.remove(car)
            for rider in car["riders"]:
                if rider["member_id"] in going:
                    book.rows.append(Entry(audit.CAR_GONE, rider["member_id"], trip.id, {
                        "leaving_from": car["from"], "leaves_at": read_time(car["leaves_at"])}))
            continue
        for rider in list(car["riders"]):
            person = book.record.member(rider["member_id"])
            if rider["member_id"] in held and person is not None and person.active:
                continue
            car["riders"].remove(rider)
            name = person.shown_to(driver) if person else "A former member"
            book.rows.append(Entry(audit.CAR_RIDER, driver.id, trip.id, {
                "rider": name, "change": "is no longer going, so their seat in your car is free"}))


def _expire_kept(trip: Trip, book: DayBook) -> None:
    """What is kept for somebody who dropped out is theirs again if they are going, and free when the time is
    over, when they leave the club or when the trip is cancelled."""
    if not trip.kept:
        return
    going = {item.member_id: item for item in trip.going}
    freed = False
    for member_id, until in list(trip.kept.items()):
        person = book.record.member(member_id)
        if member_id in going:
            del trip.kept[member_id]
            for car in trip.cars:
                for rider in car["riders"]:
                    if rider["member_id"] == member_id:
                        rider["seats"] = min(rider["seats"], going[member_id].weight)
        elif trip.cancelled or person is None or not person.active or book.now >= read_time(until):
            del trip.kept[member_id]
            freed = True
    if freed:
        free_kept(trip, book)


def free_kept(trip: Trip, book: DayBook) -> None:
    """Let go of whatever is no longer held by somebody going or somebody it is kept for."""
    _sweep_kit(trip, book)
    _sweep_cars(trip, book)
    _sweep_duties(trip, book)


def sweep(trip: Trip, book: DayBook) -> None:
    plan = book.record.meal_plans.get(trip.id)
    if plan is None or not plan.meals:
        return
    settings = book.settings.meals
    here = {}
    for item in trip.going:
        here[item.member_id] = item
    for meal in plan.meals:
        meal.skipped = [m for m in meal.skipped if m in here]
        gone = []
        for role in ("cook", "shopper"):
            holder = getattr(meal, role)
            if holder is not None and holder not in here:
                setattr(meal, role, None)
                gone.append(role)
        if gone:  # one mail per meal, even when one person held both roles
            told = set()
            for member_id in trip.contacts:
                person = book.record.members.get(member_id)
                if member_id in told or person is None or not person.active:
                    continue
                told.add(member_id)
                book.rows.append(Entry(words.COOK_GONE, member_id, trip.id,
                                       {"meal_name": meal.name, "role": " and ".join(gone)}))
    _sweep_flags(trip, plan, book, settings)
    _sweep_stock(trip, plan, book, settings)


def _sweep_flags(trip: Trip, plan: TripMeals, book: DayBook, settings) -> None:
    from . import tariffs
    flagged = []
    for meal in plan.meals:
        for flag in tariffs.rate_flags(tariffs.price_rows(book.record, trip, meal), meal, settings):
            key = f"{meal.id}:{flag['allergen']}"
            flagged.append(key)
            if key in plan.allergies_flagged:
                continue
            hears = [] if meal.cook is None else [meal.cook]
            hears += [m for m in trip.contacts if m not in hears]
            for member_id in {m: True for m in hears}:
                person = book.record.member(member_id)
                if person and person.active:
                    book.rows.append(Entry(words.ALLERGY, member_id, trip.id,
                                           {"meal_name": meal.name, "allergen": flag["allergen"]}))
    plan.allergies_flagged = flagged


def _sweep_stock(trip: Trip, plan: TripMeals, book: DayBook, settings) -> None:
    from . import tariffs
    shopped = plan.shopped
    if shopped is None:
        return
    short = tariffs.top_up(tariffs.stock_levels(book.record, trip, plan, settings), shopped.bought)
    raised = [key for key, line in short.items() if line["quantity"] > shopped.flagged.get(key, 0)]
    shopped.flagged = {key: line["quantity"] for key, line in short.items()}
    if not raised:
        return
    hears = []
    for meal in plan.meals:
        if meal.shopper is not None and meal.shopper not in hears:
            hears.append(meal.shopper)
    if not hears:
        for member_id in trip.contacts:
            if member_id not in hears:
                hears.append(member_id)
    items = "\n".join(f"{short[key]['item']}: {short[key]['quantity']} {short[key]['unit']}" for key in sorted(short))
    active = {m.id for m in book.record.members.values() if m.active}
    book.rows.extend(Entry(words.TOP_UP, m, trip.id, {"items": items}) for m in hears if m in active)


# ----- set times ----------------------------------------------------------------------------------

def reminder_time(trip: Trip, book: DayBook) -> datetime:
    """When the reminder for a trip goes out: `reminder_days` before it, at `reminder_hour` by the
    club's clock. The watcher compares this with the time four times a second."""
    zone = book.settings.zone
    day = trip_date(trip, None, zone) - timedelta(days=book.settings.reminder_days)
    return datetime(day.year, day.month, day.day, book.settings.reminder_hour, 0, tzinfo=zone)


def people_to_remind(trip: Trip, book: DayBook) -> list[Member]:
    """Everyone going who has not had a reminder for this trip yet."""
    return [member for member in book.people_going(trip) if member.id not in trip.reminded]


def send_reminders(trip: Trip, book: DayBook) -> None:
    """One reminder for each person going, once the hour has come. Somebody given a place after that
    hour is reminded on the next round."""
    if trip.cancelled or trip.has_started(book.now):
        return
    if book.now < reminder_time(trip, book):
        return
    for member in people_to_remind(trip, book):
        trip.reminded.append(member.id)
        book.rows.append(Entry(audit.REMINDER, member.id, trip.id))


def alert_contacts(trip: Trip, book: DayBook) -> None:
    """Tell the trip's contacts, once, that a place is still empty while people wait."""
    if trip.empty_place_alert_sent or trip.is_full() or not book.people_waiting(trip):
        return
    alert_from = trip.starts_at - timedelta(hours=book.settings.empty_place_alert_hours)
    if book.now < alert_from:
        return
    trip.empty_place_alert_sent = True
    for member_id in trip.contacts:
        member = book.record.member(member_id)
        if member is not None and member.active and member.organiser:
            book.rows.append(Entry(audit.EMPTY_PLACE, member.id, trip.id))


def cutoff_for(trip: Trip, book: DayBook, member: Member | None = None, days: int | None = None) -> datetime:
    """When this member's reminder is due: `reminder_hour` o'clock, `reminder_days` days before the trip's
    date, all by the member's own clock if they have a time zone, else by the club's."""
    settings = book.settings
    zone = zone_of(member, settings.zone)
    first = trip_date(trip, member, settings.zone) - timedelta(
        days=settings.reminder_days if days is None else days)
    local = datetime(first.year, first.month, first.day, settings.reminder_hour, tzinfo=zone)
    return local.astimezone(trip.starts_at.tzinfo)


def _merged_guests(have: list[dict], wanted: list[dict]) -> list[dict]:
    """The guests already there, what is said of them changed, and the new ones added at the end."""
    out = [dict(one, allergies=list(one["allergies"])) for one in have]
    for one in wanted:
        match = next((item for item in out if item["name"].lower() == one["name"].lower()), None)
        if match is None:
            out.append(new_guest(one["name"], one.get("diet", "none"), one.get("allergies")))
            continue
        if "diet" in one:
            match["diet"] = one["diet"]
        if "allergies" in one:
            match["allergies"] = list(one["allergies"])
    return out


def _set_guest_details(booking: Booking, details: dict | None) -> None:
    """What a sign-up said about the guest's diet and allergies; what it left out stays as it was."""
    for key, value in (details or {}).items():
        setattr(booking, key, value)


def chase_payments(book: DayBook) -> None:
    """Once per settlement, tell each member whose pay-by date is over and who has not paid, and the contacts."""
    symbol = book.settings.currency_symbol
    for trip_id, sheet in book.record.ledgers.items():
        trip = book.record.trips.get(trip_id)
        figures = sheet.settled
        if trip is None or figures is None or not figures.get("pay_by"):
            continue
        due = date.fromisoformat(figures["pay_by"])
        told = figures.setdefault("late_told", [])
        owed: dict[int, list[dict]] = {}
        for line in figures["payments"]:
            if not line.get("paid"):
                owed.setdefault(line["from"], []).append(line)
        for member_id, lines in owed.items():
            member = book.record.member(member_id)
            if member_id in told or member is None or date_for(member, book.now, book.settings.zone) <= due:
                continue
            told.append(member_id)
            text = " and ".join(f"{parts.text(parts.left_of(line), symbol)} to {line['to_name']}" for line in lines)
            book.rows.append(Entry(audit.PAY_LATE, member_id, trip.id, {"payments": text}))
            book.rows.append(Entry(audit.PAY_LATE_CONTACTS, None, trip.id,
                                   {"payments": text, "person": member.name}))


def _send_notes(trip: Trip, book: DayBook) -> None:
    """The joining note, once per person going, from the day and hour the club sets."""
    days = book.settings.joining_note_days
    if days is None:
        return
    for item in trip.going:
        if item.member_id in trip.noted:
            continue
        member = book.record.member(item.member_id)
        if member is not None and book.now >= cutoff_for(trip, book, member, days):
            trip.noted.append(item.member_id)
            book.rows.append(Entry(audit.JOINING_NOTE, item.member_id, trip.id))


def _decide(trip: Trip, book: DayBook) -> None:
    """Once, when the day to decide by is over: tell the contacts if too few are going, and cancel if asked."""
    if trip.decided or not trip.decide_by or trip.needs_at_least is None:
        return
    if book.now.astimezone(book.settings.zone).date().isoformat() <= trip.decide_by:
        return
    trip.decided = True
    if trip.short_by() == 0:
        return
    report = f"Going: {trip.people_going()}\nNeeded: {trip.needs_at_least}"
    if trip.cancel_if_short:
        book.lock(trip)
        report += "\nThe trip has been cancelled."
    book.rows.append(Entry(audit.TOO_FEW, None, trip.id, {"report": report}))


def _chase_deposits(trip: Trip, book: DayBook) -> None:
    """Once per member and last day: tell a going member whose deposit is short, and the contacts."""
    from .deposits import is_late, missing
    if not trip.deposit_by:
        return
    for item in trip.going:
        member = book.record.member(item.member_id)
        if member is None or item.member_id in trip.deposit_told or not is_late(trip, member, book.now, book.settings.zone):
            continue
        trip.deposit_told.append(item.member_id)
        short = missing(trip, item.member_id)
        amount = f"{book.settings.currency_symbol}{short // 100}.{short % 100:02d}"
        book.rows.append(Entry(audit.DEPOSIT_LATE, item.member_id, trip.id, {"amount": amount}))
        book.rows.append(Entry(audit.DEPOSIT_LATE_CONTACTS, None, trip.id, {"amount": amount, "person": member.name}))


def sheet_time(trip: Trip, settings: ClubSettings) -> datetime | None:
    """When the trip's sheet goes to its contacts: the set hour of the day before, in the club's time zone."""
    if settings.trip_sheet_hour is None:
        return None
    zone = settings.zone
    day = trip_date(trip, None, zone) - timedelta(days=1)
    return datetime(day.year, day.month, day.day, settings.trip_sheet_hour, tzinfo=zone)


def sheet_text(record: ClubRecord, trip: Trip, settings: ClubSettings, viewer: Member | None = None) -> str:
    """What the leaders need at the meeting point, in the club's time zone."""
    hut = trip.hut or Hut()
    lines = [trip.title, trip_time_text(trip, None, trip.starts_at, settings.zone) if trip.timezone else club_time_text(trip.starts_at, settings.zone),
             "Meeting point: " + (trip.meeting_point or "not set"), "", "Going:"]
    diets: dict[str, int] = {}
    allergies: set[str] = set()
    for booking in trip.going:
        member = record.member(booking.member_id)
        name = (member.shown_to(viewer) if viewer is not None else member.name) if member else "Former member"
        if booking.guest_name:
            name += f" + {booking.guest_name}"  # every guest, with ` + ` between
        hidden = viewer is not None and not viewer.organiser and hut.held
        if not booking.bed:
            lines.append(f"{name}: no bed needed")
        else:
            lines.append(f"{name}: {'no room' if hidden else hut.assigned.get(booking.member_id) or 'no room'}")
        own = record.diets.get(booking.member_id)
        people = [(own.diet if own else "none", own.allergies if own else [])]
        people.extend((one["diet"], one["allergies"]) for one in booking.guests)
        for diet, found in people:
            diets[diet] = diets.get(diet, 0) + 1
            allergies.update(found)
    lines += ["", "Diets: " + (", ".join(f"{diet} {diets[diet]}" for diet in sorted(diets)) or "none"),
              "Allergies: " + (", ".join(sorted(allergies)) or "none")]
    if trip.kit:
        taken = [f"{item['name']} {trip.kit_taken_of(Trip.kit_key(item['name']), True)}" for item in trip.kit
                 if trip.kit_taken_of(Trip.kit_key(item["name"]), True)]
        lines.append("Kit: " + (", ".join(taken) or "none"))
    for duty in trip.duties:
        names = []
        for member_id in duty["done_by"]:
            if member_id in trip.kept:
                continue
            person = record.member(member_id)
            names.append((person.shown_to(viewer) if viewer is not None else person.name) if person else "Former member")
        lines.append(f"{duty['name'][:1].upper() + duty['name'][1:]}: " + (", ".join(names) or "nobody"))
    return "\n".join(lines)


def _send_sheet(trip: Trip, book: DayBook) -> None:
    """Send the sheet once, an hour into the day before; a trip first seen after that time never gets one."""
    due = sheet_time(trip, book.settings)
    if due is None or trip.sheet_sent:
        return
    if book.now < due:
        trip.sheet_armed = due.isoformat()
        return
    trip.sheet_sent = True
    if trip.sheet_armed == due.isoformat():
        book.rows.append(Entry(audit.TRIP_SHEET, None, trip.id, {"sheet": sheet_text(book.record, trip, book.settings)}))


def refresh_settled_names(record: ClubRecord) -> None:
    """Accounts settled earlier keep the names of the day; they are brought up to date with `known_as`."""
    def called(member_id: int) -> str:
        member = record.member(member_id)
        return member.name if member else "Former member"
    for sheet in record.ledgers.values():
        figures = sheet.settled
        if figures is None:
            continue
        for share in figures.get("shares", []):
            share["name"] = called(share["member_id"])
        for line in figures.get("payments", []):
            line["from_name"], line["to_name"] = called(line["from"]), called(line["to"])


def validate_all(book: DayBook) -> None:
    _validate_trips(book)
    book.finish_alerts()


def _validate_trips(book: DayBook) -> None:
    refresh_settled_names(book.record)
    chase_payments(book)
    for trip in book.record.trips.values():
        _check_budget(trip, book)
        kitback.chase(trip, book)
        leaders.thank(trip, book)
        _expire_kept(trip, book)
        if not trip.is_open(book.now):
            continue
        _decide(trip, book)
        if trip.cancelled:
            continue
        book.rotate(trip)
        book.refresh_totals(trip)
        _send_sheet(trip, book)
        _chase_deposits(trip, book)
        _send_notes(trip, book)
        missing.chase(trip, book)
        for item in trip.going:
            if item.member_id in trip.reminded:
                continue
            if book.now >= cutoff_for(trip, book, book.record.member(item.member_id)):
                trip.reminder_round_done = True
                trip.reminded.append(item.member_id)
                book.rows.append(Entry(audit.REMINDER, item.member_id, trip.id))
        _check_totals(trip, book)
        _sweep_gifts(trip, book)
        _tell_watchers(trip, book)
        _sweep_kit(trip, book)
        _sweep_cars(trip, book)
        _sweep_answers(trip)
        _sweep_duties(trip, book)
        for member_id in [m for m in trip.register if not trip.is_going(m)]:
            del trip.register[member_id]
        sweep(trip, book)


def _check_budget(trip: Trip, book: DayBook) -> None:
    """The contacts are told once when the costs go over the budget, and again only after a time within it."""
    ledger = book.record.ledgers.get(trip.id)
    over = budget.over_by(trip, ledger)
    if not over:
        trip.over_budget_sent = False
        return
    if trip.over_budget_sent or trip.cancelled or (ledger is not None and ledger.settled is not None):
        return
    trip.over_budget_sent = True
    symbol = book.settings.currency_symbol
    book.rows.append(Entry(audit.OVER_BUDGET, None, trip.id,
                           {"spent": show_amount(budget.spent(ledger), symbol),
                            "planned": show_amount(budget.allowed(trip), symbol)}))


def _check_totals(trip: Trip, book: DayBook) -> None:
    if trip.empty_place_alert_sent or not trip.waiting:
        return
    if book.now < trip.starts_at - timedelta(hours=book.settings.empty_place_alert_hours):
        return
    if trip.capacity() - trip.places_taken() < 1:
        return
    trip.empty_place_alert_sent = True
    book.rows.append(Entry(audit.EMPTY_PLACE, None, trip.id))
