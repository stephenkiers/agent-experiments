"""Places on a trip: who is going, who is waiting, and what each person may see of it.

A trip is full when its places are taken; from then on people wait in the order they signed up. The
rules for one trip are applied through a `TripPlaces`.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import audit
from .audit import Entry
from .clock import trip_date, write_time
from .records import Booking, ClubRecord, Member, Trip
from .refusals import Refusal
from .settings import ClubSettings


class TripPlaces:
    """One trip at one moment; whoever must be told something is added to `notices`."""

    def __init__(self, record: ClubRecord, trip: Trip, settings: ClubSettings, now: datetime):
        self.record = record
        self.trip = trip
        self.settings = settings
        self.now = now
        self.notices: list[Entry] = []

    # ----- who has a place ---------------------------------------------------------------------

    def going(self) -> list[Member]:
        """Everyone with a place, in the order they got it."""
        people = [self.record.member(booking.member_id) for booking in self.trip.going]
        return [member for member in people if member is not None]

    def waiting(self) -> list[Member]:
        people = [self.record.member(booking.member_id) for booking in self.trip.waiting]
        return [member for member in people if member is not None]

    def places_taken(self) -> int:
        """A booking with a guest takes two places."""
        return sum(booking.seats for booking in self.trip.going)

    def free_places(self) -> int:
        """Never below zero, even when the number of places was lowered."""
        return max(0, self.trip.capacity() - self.places_taken())

    def status_of(self, member_id: int) -> dict:
        """`me` on a trip: going, waiting with a position, or none."""
        if self.trip.is_going(member_id):
            return {"status": "going"}
        position = self.trip.waiting_position(member_id)
        if position is None:
            return {"status": "none"}
        return {"status": "waiting", "position": position}

    # ----- signing up and dropping out ---------------------------------------------------------

    def sign_up(self, member: Member, guest_name: str | None = None) -> dict:
        """Take a place, or join the end of the waiting list when the trip is full."""
        self._refuse_if_closed("sign up")
        booking = self.trip.lookup(member.id)
        if booking is None:
            booking = Booking(member.id, guest_name)
            fits = not self.trip.waiting and booking.seats <= self.free_places()
            (self.trip.going if fits else self.trip.waiting).append(booking)
        elif guest_name and not booking.guest_name:
            if self.trip.is_going(member.id) and self.free_places() < 1:
                raise Refusal(409, "There is no free place for a guest on this trip.", "no_place_for_guest")
            booking.guest_name = guest_name
        return self.status_of(member.id)

    def drop_out(self, member: Member) -> dict:
        """Give up a place, or leave the waiting list; whoever is next moves up."""
        self._refuse_if_closed("drop out")
        booking = self.trip.lookup(member.id)
        if booking is not None:
            self.trip.strike(booking)
            self.move_up()
        return self.status_of(member.id)

    def move_up(self) -> None:
        """Give free places to the people waiting, first come first served, and tell them."""
        while self.trip.waiting and self.trip.waiting[0].seats <= self.free_places():
            booking = self.trip.waiting.pop(0)
            self.trip.going.append(booking)
            self.notices.append(Entry(audit.MOVED_UP, booking.member_id, self.trip.id))

    def _refuse_if_closed(self, what: str) -> None:
        if self.trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can join it.", "trip_cancelled")
        if self.trip.has_started(self.now):
            raise Refusal(409, f"This trip has already started, so it is too late to {what}.", "trip_started")

    # ----- set times -----------------------------------------------------------------------------

    def reminder_time(self) -> datetime:
        """`reminder_days` before the trip's date, at `reminder_hour`, in the club's time zone."""
        day = trip_date(self.trip, None, self.settings.zone) - timedelta(days=self.settings.reminder_days)
        return datetime(day.year, day.month, day.day, self.settings.reminder_hour, tzinfo=self.settings.zone)

    def remind(self) -> None:
        """Everyone going is reminded once."""
        if self.now < self.reminder_time() or not self.trip.is_open(self.now):
            return
        for member in self.going():
            if member.id not in self.trip.reminded:
                self.trip.reminded.append(member.id)
                self.notices.append(Entry(audit.REMINDER, member.id, self.trip.id))

    # ----- what people may see -------------------------------------------------------------------

    def view(self, viewer: Member) -> dict:
        """A trip as `GET /trips/{id}` answers it. Organisers see everyone with their phone number; a
        member who is going sees who else is, as "Mary O."."""
        trip = self.trip
        page = {"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
                "places": trip.places, "places_taken": self.places_taken(), "cancelled": trip.cancelled,
                "contacts": list(trip.contacts), "me": self.status_of(viewer.id)}
        if viewer.organiser:
            page["going"] = [self._line(member) for member in self.going()]
            page["waiting"] = [self._line(member) for member in self.waiting()]
        elif trip.is_going(viewer.id):
            page["going"] = [{"name": member.short_name} for member in self.going()]
        return page

    def _line(self, member: Member) -> dict:
        booking = self.trip.lookup(member.id)
        return {"member_id": member.id, "name": member.name, "phone": member.phone,
                "guest_name": booking.guest_name if booking else None,
                "guests": booking.names if booking else []}
