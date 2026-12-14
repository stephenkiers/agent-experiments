"""Setting up trips, booking places and seeing who is coming.

Every method may also raise sqlite3.Error, ClockError or OSError (reading the clock).
"""

from dataclasses import dataclass, replace
from datetime import datetime
from enum import Enum

from walking import messages, rules
from walking.clock import Clock
from walking.config import Config
from walking.domain import Booking, BookingStatus, Member, Reason, Refused, Trip
from walking.settle import settle, stored_member
from walking.store import Store, Tx

_MOST_TRIPS_LISTED = 500


class Unchanged(Enum):
    """The caller said nothing about the guest, as distinct from "no guest"."""

    GUEST = "guest"


@dataclass(frozen=True)
class TripChange:
    title: str | None
    starts_at: datetime | None
    places: int | None
    contacts: list[int] | None


@dataclass(frozen=True)
class Standing:
    """Where a member's booking stands."""

    status: BookingStatus
    position: int | None
    """Place in the waiting list, from 1; None when going."""
    guest_name: str | None


@dataclass(frozen=True)
class Attendee:
    member: Member
    guest_name: str | None


@dataclass(frozen=True)
class TripSummary:
    trip: Trip
    places_taken: int


@dataclass(frozen=True)
class TripDetail:
    summary: TripSummary
    going: list[Attendee]
    waiting: list[Attendee]
    contacts: list[Member]
    standing: Standing | None


def _standing(bookings: list[Booking], member_id: int) -> Standing | None:
    for booking in bookings:
        if booking.member_id == member_id:
            position = None
            if booking.status is BookingStatus.WAITING:
                ids = [b.member_id for b in rules.waiting_list(bookings)]
                position = ids.index(member_id) + 1
            return Standing(booking.status, position, booking.guest_name)
    return None


def _find_booking(bookings: list[Booking], member_id: int) -> Booking | None:
    return next((b for b in bookings if b.member_id == member_id), None)


def _trip(tx: Tx, trip_id: int) -> Trip:
    trip = tx.trip(trip_id)
    if trip is None:
        raise Refused(Reason.NOT_FOUND, "no such trip")
    return trip


def _require_open(trip: Trip, now: datetime) -> None:
    if trip.cancelled:
        raise Refused(Reason.CONFLICT, "this trip has been cancelled")
    if trip.started(now):
        raise Refused(Reason.CONFLICT, "this trip has already started")


def _require_future(starts_at: datetime, now: datetime) -> None:
    if starts_at <= now:
        raise Refused(Reason.INVALID, "starts_at must be in the future")


def _subject_of(tx: Tx, caller: Member, member_id: int | None) -> Member:
    """The member a booking request is about: the caller, or one an organiser names."""
    if member_id is None:
        return caller
    if not caller.organiser:
        raise Refused(Reason.FORBIDDEN, "only an organiser can act for another member")
    member = tx.member(member_id)
    if member is None or not member.active:
        raise Refused(Reason.NOT_FOUND, "no such member")
    return member


class Trips:
    def __init__(self, store: Store, clock: Clock, config: Config) -> None:
        self._store = store
        self._clock = clock
        self._config = config

    def create(
        self, creator: Member, title: str, starts_at: datetime, places: int, key: str | None
    ) -> int:
        """Set up a trip with its creator as contact.

        Repeating a request with the same `key` returns the first trip's id.
        Precondition: `creator` is an organiser. Raises Refused: INVALID for a
        start not in the future, CONFLICT for a key reused with other details.
        """
        with self._store.transaction() as tx:
            if key is not None:
                first = tx.trip_by_request_key(creator.id, key)
                if first is not None:
                    if (first.title, first.starts_at, first.places) != (title, starts_at, places):
                        raise Refused(Reason.CONFLICT, "that Idempotency-Key was already used")
                    return first.id
            now = self._clock.now()
            _require_future(starts_at, now)
            trip_id = tx.add_trip(title, starts_at, places, creator.id, key)
            tx.set_contacts(trip_id, [creator.id])
            settle(tx, trip_id, now, self._config)
            return trip_id

    def change(self, trip_id: int, change: TripChange) -> None:
        """Change a trip that has not started. Booked members hear of a new title or time.

        Fewer places than are taken leaves the trip over-full. Raises Refused:
        NOT_FOUND, CONFLICT (cancelled or started) or INVALID (past start, or a
        contact who is not an organiser).
        """
        with self._store.transaction() as tx:
            now = self._clock.now()
            before = _trip(tx, trip_id)
            _require_open(before, now)
            after = replace(
                before,
                title=before.title if change.title is None else change.title,
                starts_at=before.starts_at if change.starts_at is None else change.starts_at,
                places=before.places if change.places is None else change.places,
            )
            moved = after.starts_at != before.starts_at
            if moved:
                _require_future(after.starts_at, now)
            tx.save_trip(after)
            if change.contacts is not None:
                self._set_contacts(tx, trip_id, change.contacts)
            if moved or after.title != before.title:
                for booking in tx.bookings(trip_id):
                    if moved:
                        # A new start time needs its own reminder.
                        tx.save_booking(replace(booking, reminded=False))
                    member = stored_member(tx, booking.member_id)
                    tx.queue_mail(messages.trip_changed(member, before, after, self._config))
            settle(tx, trip_id, now, self._config)

    def _set_contacts(self, tx: Tx, trip_id: int, member_ids: list[int]) -> None:
        for member_id in member_ids:
            member = tx.member(member_id)
            if member is None or not member.active or not member.organiser:
                raise Refused(Reason.INVALID, "contacts must all be organisers")
        tx.set_contacts(trip_id, sorted(set(member_ids)))

    def cancel(self, trip_id: int) -> None:
        """Cancel a trip and tell everyone booked. Cancelling again does nothing.

        Raises Refused: NOT_FOUND, or CONFLICT once the trip has started.
        """
        with self._store.transaction() as tx:
            trip = _trip(tx, trip_id)
            if trip.cancelled:
                return
            _require_open(trip, self._clock.now())
            tx.save_trip(replace(trip, cancelled=True))
            for booking in tx.bookings(trip_id):
                member = stored_member(tx, booking.member_id)
                tx.queue_mail(messages.cancelled(member, trip, self._config))

    def sign_up(
        self,
        caller: Member,
        trip_id: int,
        member_id: int | None,
        guest_name: str | None | Unchanged,
    ) -> Standing:
        """Book a member on a trip, or change the guest on their booking.

        Repeating a request changes nothing. A new booking goes on the waiting list
        if it does not fit, or if someone already waiting could use the free places.
        Raises Refused: NOT_FOUND, FORBIDDEN, or CONFLICT (cancelled, started, or
        no room for an added guest).
        """
        with self._store.transaction() as tx:
            now = self._clock.now()
            trip = _trip(tx, trip_id)
            member = _subject_of(tx, caller, member_id)
            _require_open(trip, now)
            bookings = tx.bookings(trip_id)
            current = _find_booking(bookings, member.id)
            if current is None:
                guest = None if isinstance(guest_name, Unchanged) else guest_name
                self._add_booking(tx, trip, member, guest, bookings)
            elif not isinstance(guest_name, Unchanged) and guest_name != current.guest_name:
                self._change_guest(tx, trip, member, current, guest_name, bookings)
            settle(tx, trip_id, now, self._config)
            standing = _standing(tx.bookings(trip_id), member.id)
            if standing is None:
                raise AssertionError("a sign-up left no booking")
            return standing

    def _add_booking(
        self,
        tx: Tx,
        trip: Trip,
        member: Member,
        guest_name: str | None,
        bookings: list[Booking],
    ) -> None:
        booking = Booking(
            trip.id,
            member.id,
            guest_name,
            BookingStatus.GOING,
            tx.next_queue_no(trip.id),
            offered=False,
            reminded=False,
        )
        free = trip.places - rules.places_taken(bookings)
        if booking.places > free or rules.someone_waiting_fits(bookings, free):
            booking = replace(booking, status=BookingStatus.WAITING)
        tx.save_booking(booking)
        tx.queue_mail(messages.booked(member, trip, booking, self._config))

    def _change_guest(
        self,
        tx: Tx,
        trip: Trip,
        member: Member,
        current: Booking,
        guest_name: str | None,
        bookings: list[Booking],
    ) -> None:
        changed = replace(current, guest_name=guest_name)
        if changed.places > current.places:
            free = trip.places - rules.places_taken(bookings)
            going = current.status is BookingStatus.GOING
            others = [b for b in bookings if b.member_id != member.id]
            if free < 1 or (going and rules.someone_waiting_fits(others, free)):
                raise Refused(
                    Reason.CONFLICT,
                    "the trip is full, so a guest cannot be added; your booking is unchanged",
                )
        if changed.places != current.places:
            changed = replace(changed, offered=False)
        tx.save_booking(changed)
        tx.queue_mail(messages.booked(member, trip, changed, self._config))

    def accept(self, caller: Member, trip_id: int, member_id: int | None) -> Standing:
        """Take a free place from the waiting list. Accepting again does nothing.

        Raises Refused: NOT_FOUND, FORBIDDEN, or CONFLICT (cancelled, started,
        not on the waiting list, or the place has gone).
        """
        with self._store.transaction() as tx:
            now = self._clock.now()
            trip = _trip(tx, trip_id)
            member = _subject_of(tx, caller, member_id)
            _require_open(trip, now)
            bookings = tx.bookings(trip_id)
            current = _find_booking(bookings, member.id)
            if current is None:
                raise Refused(Reason.CONFLICT, "you are not on the waiting list for this trip")
            if current.status is BookingStatus.WAITING:
                if current.places > trip.places - rules.places_taken(bookings):
                    raise Refused(Reason.CONFLICT, "sorry, the place has gone")
                going = replace(current, status=BookingStatus.GOING, offered=False)
                tx.save_booking(going)
                tx.queue_mail(messages.booked(member, trip, going, self._config))
            settle(tx, trip_id, now, self._config)
            return Standing(BookingStatus.GOING, None, current.guest_name)

    def drop_out(self, caller: Member, trip_id: int, member_id: int | None) -> None:
        """Remove a member's booking. Does nothing if there is none.

        Raises Refused: NOT_FOUND, FORBIDDEN, or CONFLICT (cancelled or started).
        """
        with self._store.transaction() as tx:
            now = self._clock.now()
            trip = _trip(tx, trip_id)
            member = _subject_of(tx, caller, member_id)
            _require_open(trip, now)
            if _find_booking(tx.bookings(trip_id), member.id) is None:
                return
            tx.delete_booking(trip_id, member.id)
            tx.queue_mail(messages.dropped_out(member, trip, self._config))
            settle(tx, trip_id, now, self._config)

    def list_trips(self, include_past: bool) -> list[TripSummary]:
        """Upcoming trips, cancelled ones included; past ones only if asked.

        At most the latest 500 are returned. Cannot be refused.
        """
        with self._store.transaction() as tx:
            after = None if include_past else self._clock.now()
            return [
                TripSummary(trip, rules.places_taken(tx.bookings(trip.id)))
                for trip in tx.trips(after, _MOST_TRIPS_LISTED)
            ]

    def detail(self, caller: Member, trip_id: int) -> TripDetail:
        """Everything about a trip; the caller decides what to reveal.

        Raises Refused (NOT_FOUND).
        """
        with self._store.transaction() as tx:
            trip = _trip(tx, trip_id)
            bookings = tx.bookings(trip_id)
            going = [b for b in bookings if b.status is BookingStatus.GOING]
            return TripDetail(
                summary=TripSummary(trip, rules.places_taken(bookings)),
                going=[Attendee(stored_member(tx, b.member_id), b.guest_name) for b in going],
                waiting=[
                    Attendee(stored_member(tx, b.member_id), b.guest_name)
                    for b in rules.waiting_list(bookings)
                ],
                contacts=tx.contacts(trip_id),
                standing=_standing(bookings, caller.id),
            )

    def run_due_work(self) -> None:
        """Do whatever the clock has made due on every trip that is still open."""
        with self._store.transaction() as tx:
            now = self._clock.now()
            for trip_id in tx.open_trip_ids(now):
                settle(tx, trip_id, now, self._config)
