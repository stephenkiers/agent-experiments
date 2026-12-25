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
from typing import Iterator

from . import checks
from .access import AccessRecord, Doorkeeper
from .clock import Clock, write_time
from .common import Counter, load_rules
from .core import DayBook, close_accounts, validate_all
from .limits import raise_limit
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found, organisers_only
from .settings import ClubSettings, ServerSettings
from .storage import Storage


class Caller:
    """Who a request says it comes from: a session, or an address header."""

    def __init__(self, bearer: str | None, header_email: str | None):
        self.bearer = bearer
        self.header_email = header_email


class ClubOffice:
    def __init__(self, record: ClubRecord, access: AccessRecord, settings: ClubSettings,
                 server: ServerSettings, storage: Storage, post: Counter, clock: Clock):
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
    def _work(self) -> Iterator[DayBook]:
        with self._lock:
            before = self._snapshot()
            book = DayBook(self.record, self.settings, self.clock.now(), [])
            validate_all(book)  # the request sees the club as it stands now
            try:
                yield book
            except Refusal:
                self._finish(book, before)  # a refusal changes nothing, but due work still counts
                raise
            validate_all(book)  # and whatever it set in motion happens at once
            book.rows.extend(close_accounts(self.record, self.settings, book.now))  # cabins
            self._finish(book, before)

    def _finish(self, book: DayBook, before: str) -> None:
        """Save, then post: a mail is never sent for a change that was not kept."""
        slips = self.post.count(self.record, book.rows, book.now)
        if slips or self._snapshot() != before:
            self._save()
        if slips:
            failures_before = len(self.record.mail_failures)
            self.post.send_all(self.record, slips, book.now)
            if len(self.record.mail_failures) != failures_before:
                self._save()

    def _snapshot(self) -> str:
        club = self.record
        rows: list = [club.log, club.mail_failures, club.old_waiting_positions]
        for m in club.members.values():
            rows.append([m.id, m.email, m.name, m.phone, m.organiser, m.active])
        for t in club.trips.values():
            rows.append([t.id, t.title, write_time(t.starts_at), t.places, t.created_by, t.contacts, t.cancelled,
                         [(b.member_id, b.guest_name) for b in t.going],
                         [(b.member_id, b.guest_name) for b in t.waiting],
                         t.offer and t.offer.to_dict(), t.reminded, t.empty_place_alert_sent,
                         t.reminder_round_done, t.hut and t.hut.to_dict()])
        for key, plan in club.meal_plans.items():
            rows.append([key, plan.to_dict()])
        for key, diet in club.diets.items():
            rows.append([key, diet.diet, diet.allergies, diet.notes])
        for key, sheet in club.ledgers.items():
            rows.append([key, sheet.log, sheet.late_drops, sheet.next_cost_id, sheet.settled,
                         [(c.id, c.description, c.amount_pence, c.paid_by, c.entered_by, c.at) for c in sheet.costs]])
        return json.dumps([rows, self.access.to_dict()], sort_keys=True)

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
        with self._work() as book:
            email = checks.text(body, "email", "email address") or ""
            return self._doorkeeper(book).ask_for_link(email, book.rows)

    def log_in(self, body: dict) -> dict:
        with self._work() as book:
            token = checks.text(body, "token", "login link") or ""
            return self._doorkeeper(book).log_in(token)

    def _doorkeeper(self, book: DayBook) -> Doorkeeper:
        return Doorkeeper(self.record, self.access, book.now, self.server.header_login)

    def _who(self, book: DayBook, caller: Caller) -> Member:
        return self._doorkeeper(book).who_is_asking(caller.bearer, caller.header_email)

    def _organiser(self, book: DayBook, caller: Caller) -> Member:
        member = self._who(book, caller)
        if not member.organiser:
            raise organisers_only()
        return member

    # ----- members -------------------------------------------------------------------------------

    def add_member(self, caller: Caller, body: dict) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            member = raise_limit(
                self.record,
                email=checks.text(body, "email", "email address") or "",
                name=checks.text(body, "name", "name") or "",
                phone=checks.text(body, "phone", "phone number", required=False) or "",
                organiser=checks.yes_or_no(body, "organiser", "organiser choice"),
            )
            self._log(book, organiser, "added a member", member=member)
            return {"id": member.id}

    def remove_member(self, caller: Caller, member_id: int) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            member = self.record.member(member_id)
            if member is None:
                raise not_found("member")
            if member.active:
                self._log(book, organiser, "removed a member", member=member)
                member.active = False
                book.purge(member)
            return {}

    # ----- trips: organisers -----------------------------------------------------------------------

    def create_trip(self, caller: Caller, body: dict) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            trip = Trip(
                id=self.record.next_trip_id(),
                title=self._title(body, required=True),
                starts_at=checks.time(body, "starts_at", "start time"),
                places=checks.whole_number(body, "places", "number of places"),
                created_by=organiser.id,
                contacts=[organiser.id],
            )
            self.record.trips[trip.id] = trip
            self._log(book, organiser, "created a trip", trip=trip)
            return {"id": trip.id}

    def cancel_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            trip = self._trip(trip_id)
            if not trip.cancelled:
                book.lock(trip)
                self._log(book, organiser, "cancelled a trip", trip=trip)
            return {}

    def _title(self, body: dict, required: bool) -> str | None:
        title = checks.text(body, "title", "trip title", required)
        if title is not None and not title:
            raise bad_request("Please give the trip a title.", "title_required")
        return title

    # ----- trips: anyone logged in ----------------------------------------------------------------

    def accept(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            member = self._who(book, caller)
            return book.confirm(self._trip(trip_id), member)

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

    def read_log(self, caller: Caller) -> dict:
        with self._work() as book:
            self._organiser(book, caller)
            return {"log": list(self.record.log)}

    def mail_failures(self, caller: Caller) -> dict:
        with self._work() as book:
            self._organiser(book, caller)
            return {"failures": list(self.record.mail_failures)}

    def _log(self, book: DayBook, by: Member, action: str, member: Member | None = None,
             trip: Trip | None = None) -> None:
        """what an organiser did, to whom and when."""
        self.record.log.append({
            "at": write_time(book.now),
            "by": by.email,
            "action": action,
            "member": member.email if member else None,
            "trip_id": trip.id if trip else None,
        })

    # ----- shared costs of a trip (see settling.py) ---------------------------------------------------

    def _timetable(self, book: DayBook):
        from .common import Timetable
        return Timetable(self.record, self.rules, book)

    def add_cost(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as book:
            by = self._who(book, caller)
            return self._timetable(book).add_slot(self._trip(trip_id), by, body)

    def change_cost(self, caller: Caller, trip_id: int, cost_id: int, body: dict) -> dict:
        with self._work() as book:
            by = self._who(book, caller)
            return self._timetable(book).move_slot(self._trip(trip_id), by, cost_id, body)

    def delete_cost(self, caller: Caller, trip_id: int, cost_id: int) -> dict:
        with self._work() as book:
            by = self._who(book, caller)
            return self._timetable(book).drop_slot(self._trip(trip_id), by, cost_id)

    def list_costs(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            viewer = self._who(book, caller)
            return self._timetable(book).slots(self._trip(trip_id), viewer)

    def read_cost_log(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            self._organiser(book, caller)
            return self._timetable(book).history(self._trip(trip_id))

    def settlement(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            viewer = self._who(book, caller)
            return self._timetable(book).overview(self._trip(trip_id), viewer)

    def settle_costs(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            trip = self._trip(trip_id)
            if self._timetable(book).publish(trip):
                self._log(book, organiser, "settled the costs of a trip", trip=trip)
            return {}

    def reopen_costs(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            trip = self._trip(trip_id)
            if self._timetable(book).rewind(trip):
                self._log(book, organiser, "reopened the costs of a trip", trip=trip)
            return {}
