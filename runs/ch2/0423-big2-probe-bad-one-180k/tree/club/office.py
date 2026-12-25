"""The club office: the one door every request and every tick of the clock goes through.

Each piece of work happens under one lock: read the clock, apply the club's rules, do anything
that has fallen due, save to disk, and only then post the mail. The web layer calls these methods
and never touches the records itself.
"""

from __future__ import annotations

import json
import re
import threading
import time as wall_clock
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from contextlib import contextmanager
from typing import Iterator

from . import away, checks, questions, register
from .access import AccessRecord, Doorkeeper
from .cabin_records import Hut, Room
from .clock import Clock, write_time
from . import audit
from .audit import Entry
from .common import Counter, load_rules
from .core import DayBook, close_accounts, sheet_text, validate_all
from .meal_input import day
from .meal_records import Meal, TripMeals
from .limits import change_details, check_second, raise_limit, trim_key
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found, organisers_only
from .settings import ClubSettings, ServerSettings
from .storage import Storage


# Details of a trip that are a day: a copy of the trip has them moved by as many days as it is later.
COPIED_DATES = ("opens_on", "answers_by", "deposit_by", "decide_by")


def _came_along(trip, name: str) -> bool:
    """Whether the copy has the arrangement `name` (as against the value of a trip nobody set it on)."""
    if name == "deposit":
        return trip.deposit_pence is not None
    if name == "budget":
        return trip.budget_pence is not None
    if name in COPIED_DATES or name == "needs_at_least":
        return getattr(trip, name) is not None
    return bool(getattr(trip, name))


class Caller:
    """Who a request says it comes from: a session, or an address header."""

    def __init__(self, bearer: str | None, header_email: str | None):
        self.bearer = bearer
        self.header_email = header_email


def _given(value):
    """A value read from a request, or None when the request did not mention it."""
    return None if value is checks.MISSING else value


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
            self._forget_old_mail(book.now)
            checkpoint, mails = self._snapshot(), len(book.rows)
            book.timed = mails
            try:
                yield book
            except Refusal as problem:
                self._put_back(checkpoint)  # a refusal changes nothing, but due work still counts
                del book.rows[mails:]
                if book.intent is not None and problem.status == 409:
                    self.record.log.append({**book.intent, "at": write_time(book.now), "refused": problem.message})
                self._finish(book, before)
                raise
            validate_all(book)  # and whatever it set in motion happens at once
            book.rows.extend(close_accounts(self.record, self.settings, book.now))  # cabins
            self._finish(book, before)

    def _forget_old_mail(self, now) -> None:
        from datetime import timedelta
        from .common import MAIL_DAYS
        cutoff = write_time(now - timedelta(hours=24 * MAIL_DAYS))
        if any(one["at"] <= cutoff for one in self.record.mailbox):
            self.record.mailbox[:] = [one for one in self.record.mailbox if one["at"] > cutoff]

    def _put_back(self, snapshot: str) -> None:
        """Undo whatever a refused request had already changed, in place."""
        record, access = json.loads(snapshot)
        self.record.__dict__.update(ClubRecord.from_dict(record).__dict__)
        self.access.__dict__.update(AccessRecord.from_dict(access).__dict__)

    def _finish(self, book: DayBook, before: str) -> None:
        """Save, then post: a mail is never sent for a change that was not kept."""
        if book.actor is not None:  # nobody is mailed about what they have just done themselves
            kept = []
            actor = self.record.member(book.actor)
            for number, row in enumerate(book.rows):
                if row.kind in audit.NO_SELF_MAIL and number >= book.timed:
                    if row.member_id == book.actor:
                        if actor is not None and not actor.own_copies:
                            continue  # they asked not to be mailed about what they do themselves
                    if row.member_id is None:
                        row.skip = book.actor
                kept.append(row)
            book.rows[:] = kept
        slips = self.post.count(self.record, book.rows, book.now)
        if slips or self._snapshot() != before:
            self._save()
        if slips:
            self.post.send_all(self.record, slips, book.now)
            self._save()

    def _snapshot(self) -> str:
        """Everything that is kept, as one text, to see whether a piece of work changed anything."""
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
        member = self._doorkeeper(book).who_is_asking(caller.bearer, caller.header_email)
        book.actor = member.id
        return member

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
                timezone=checks.timezone(body),
                known_as=checks.known_as(body),
                body=body,
            )
            self._log(book, organiser, "added a member", member=member)
            return {"id": member.id}

    def change_member(self, caller: Caller, member_id: int, body: dict) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            member = self.record.member(member_id)
            if member is None or not member.active:
                raise not_found("member")
            before, second = member.email, member.second_email
            change_details(self.record, member, body)
            self._drop_links_to(member, second)
            if member.email != before:  # a link sent to the old address must not log anyone in
                self.access.links = {t: link for t, link in self.access.links.items()
                                     if link["member_id"] != member.id}
            self._log(book, organiser, "changed a member's details", member=member)
            return {}

    def me(self, caller: Caller) -> dict:
        with self._work() as book:
            return self._own_page(self._who(book, caller), book)

    def set_emergency(self, caller: Caller, body: dict, member_id: int | None = None) -> dict:
        """Set or replace an emergency contact: the caller's, or for an organiser another member's."""
        with self._work() as book:
            member, organiser = self._emergency_owner(book, caller, member_id)
            found = checks.emergency(body)
            if member.emergency != found:
                member.emergency = found
                self._did(book, organiser or member, "set a member's emergency contact", member=member)
            return {}

    def clear_emergency(self, caller: Caller, member_id: int | None = None) -> dict:
        with self._work() as book:
            member, organiser = self._emergency_owner(book, caller, member_id)
            if member.emergency is not None:
                member.emergency = None
                self._did(book, organiser or member, "removed a member's emergency contact", member=member)
            return {}

    def _emergency_owner(self, book: DayBook, caller: Caller, member_id: int | None):
        if member_id is None:
            return self._who(book, caller), None
        organiser = self._organiser(book, caller)
        member = self.record.member(member_id)
        if member is None or not member.active:
            raise not_found("member")
        return member, organiser

    def trip_emergency(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            self._organiser(book, caller)
            trip = self._trip(trip_id)
            people = []
            for item in trip.going:
                member = self.record.member(item.member_id)
                people.append({"member_id": item.member_id, "name": member.name if member else "Former member",
                               "guest_name": item.guest_name or None, "guests": item.names,
                               "emergency": dict(member.emergency) if member and member.emergency else None})
            return {"people": people}

    def change_me(self, caller: Caller, body: dict) -> dict:
        with self._work() as book:
            member = self._who(book, caller)
            if not any(key in body for key in ("timezone", "known_as", "second_email", "own_copies")):
                raise bad_request("Please give a time zone or a name to be known as.", "nothing_to_change")
            if "own_copies" in body and not isinstance(body["own_copies"], bool):
                raise bad_request("Whether you want copies of what you do must be true or false.", "own_copies_bad")
            zone = checks.timezone(body) if "timezone" in body else None
            known = checks.known_as(body) if "known_as" in body else None
            if "second_email" in body:
                second = check_second(self.record, member, member.email, body)
                if second != member.second_email:
                    old, member.second_email = member.second_email, second
                    self._drop_links_to(member, old)
                    self._did(book, member, "changed their second address", member=member)
            if "own_copies" in body and body["own_copies"] != member.own_copies:
                member.own_copies = body["own_copies"]
                self._did(book, member, "changed whether they have copies of what they do", member=member)
            if "timezone" in body:
                member.timezone = zone
            if "known_as" in body:
                member.known_as = known
            return self._own_page(member, book)

    def _drop_links_to(self, member: Member, old_second: str | None) -> None:
        """Links sent to a second address that was changed or cleared no longer log anybody in."""
        if old_second and trim_key(old_second) != trim_key(member.second_email or ""):
            gone = trim_key(old_second)
            self.access.links = {t: link for t, link in self.access.links.items()
                                 if not (link["member_id"] == member.id and link.get("address") == gone)}

    def _own_page(self, member: Member, book: DayBook) -> dict:
        return {"away": away.shown(member, book.now, self.settings.zone), "id": member.id, "name": member.entered_name, "known_as": member.known_as,
                "emergency": dict(member.emergency) if member.emergency else None,
                "email": member.email, "second_email": member.second_email, "phone": member.phone,
                "organiser": member.organiser, "timezone": member.timezone, "own_copies": member.own_copies}

    def send_message(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """Write to the people going on a trip, waiting for it, or both."""
        with self._work() as book:
            sender = self._who(book, caller)
            trip = self._trip(trip_id)
            if not sender.organiser and trip.leader_id != sender.id:
                raise organisers_only()
            text, to = body.get("text"), body.get("to", "going")
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
                raise bad_request("The message must be 1 to 2000 characters of text.", "message_text_bad")
            if to not in ("going", "waiting", "everyone"):
                raise bad_request("A message goes to going, waiting or everyone.", "message_to_bad")
            if to != "going" and not sender.organiser:
                raise Refusal(403, "The leader can only write to the people who are going.", "leader_going_only")
            text = text.strip()
            used = [item["id"] for one in self.record.trips.values() for item in one.messages]
            number = max(used, default=0) + 1
            trip.messages.append({"id": number, "at": write_time(book.now), "from_id": sender.id,
                                  "to": to, "text": text})
            booked = (trip.going if to != "waiting" else []) + (trip.waiting if to != "going" else [])
            for item in booked:
                reader = self.record.member(item.member_id)
                if reader is None or not reader.active:
                    continue
                book.rows.append(Entry(audit.MESSAGE, reader.id, trip.id,
                                       {"text": text, "sender": sender.shown_to(reader)}))
            self._did(book, sender, "sent a message about a trip", trip=trip)
            return {"id": number}

    def read_messages(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            viewer = self._who(book, caller)
            trip = self._trip(trip_id)
            if viewer.organiser:
                seen = ("going", "waiting", "everyone")
            elif trip.is_going(viewer.id):
                seen = ("going", "everyone")
            elif trip.lookup(viewer.id) is not None:
                seen = ("waiting", "everyone")
            else:
                raise Refusal(403, "Only people booked on this trip can read its messages.", "not_booked")
            rows = []
            for item in trip.messages:
                if item["to"] not in seen:
                    continue
                author = self.record.member(item["from_id"]) if item["from_id"] is not None else None
                rows.append({"id": item["id"], "at": item["at"],
                             "from_name": author.shown_to(viewer) if author else "Former member",
                             "to": item["to"], "text": item["text"]})
            return {"messages": rows}

    def take_kit(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as book:
            asker = self._who(book, caller)
            trip = self._trip(trip_id)
            member, other = self._member_acted_for(asker, body)
            name, count = body.get("name"), body.get("count")
            if not isinstance(name, str) or not name.strip():
                raise bad_request("Please give the name of the kit.", "kit_name_required")
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise bad_request("The count must be a whole number of 0 or more.", "kit_count_bad")
            key = Trip.kit_key(name)
            item = next((one for one in trip.kit if Trip.kit_key(one["name"]) == key), None)
            if item is None:
                raise not_found("kit")
            self._intend(book, asker, "took or returned kit for a member" if other else "took or returned kit",
                         member=member, trip=trip)
            if trip.cancelled:
                raise Refusal(409, "This trip has been cancelled, so kit cannot be taken.", "trip_cancelled")
            if trip.has_started(book.now):
                raise Refusal(409, "This trip has already started, so kit cannot be changed.", "trip_started")
            booking = next((one for one in trip.going if one.member_id == member.id), None)
            if booking is None:
                raise Refusal(409, "Kit can only be taken by someone who is going on the trip.", "not_going")
            if count > booking.weight:
                raise Refusal(409, "Each person can have one of each item, or two with a guest.", "kit_per_person")
            have = trip.kit_taken.get(member.id, {}).get(key, 0)
            if count - have > trip.kit_free(item):
                raise Refusal(409, "There is not that much of that kit left.", "kit_short")
            if count != have:
                mine = trip.kit_taken.setdefault(member.id, {})
                if count:
                    mine[key] = count
                else:
                    mine.pop(key, None)
                if not mine:
                    trip.kit_taken.pop(member.id, None)
                self._did(book, asker, "took or returned kit for a member" if other else "took or returned kit",
                          member=member, trip=trip)
            return {}

    def list_kit(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            viewer = self._who(book, caller)
            trip = self._trip(trip_id)
            if not viewer.organiser and not trip.is_going(viewer.id):
                raise Refusal(403, "Only organisers and people going on the trip can see its kit.", "not_on_trip")
            rows = []
            started = trip.has_started(book.now)
            for item in trip.kit:
                key = Trip.kit_key(item["name"])
                row = {"name": item["name"], "count": item["count"], "free": trip.kit_free(item),
                       "mine": trip.kit_taken.get(viewer.id, {}).get(key, 0)}
                if viewer.organiser:
                    holders = trip.kept_last([m for m in [one.member_id for one in trip.going] + list(trip.kept)
                                              if trip.kit_taken.get(m, {}).get(key)])
                    row["taken_by"] = [
                        {"member_id": m, "name": self.record.member(m).name
                         if self.record.member(m) else "Former member",
                         "count": trip.kit_taken[m][key],
                         "returned": trip.kit_returned(m, key) if started else 0,
                         "lost": trip.kit_lost(m, key) if started else 0,
                         "out": trip.kit_out(m, key, book.now),
                         "kept_until": trip.kept_until(m)}
                        for m in holders]
                rows.append(row)
            return {"kit": rows}

    def rates(self, caller: Caller) -> dict:
        with self._work() as book:
            self._who(book, caller)
            return {"rates": dict(self.settings.exchange_rates)}

    def stats(self, caller: Caller) -> dict:
        with self._work() as book:
            self._organiser(book, caller)
            upcoming = [trip for trip in self.record.trips.values() if trip.is_open(book.now)]
            return {"members": len([m for m in self.record.members.values() if m.active]),
                    "upcoming_trips": len(upcoming),
                    "places": sum(trip.places for trip in upcoming),
                    "places_taken": sum(trip.places_taken() for trip in upcoming),
                    "waiting": sum(len(trip.waiting) for trip in upcoming),
                    "no_shows": sum(register.count_absent(trip) for trip in self.record.trips.values()
                                    if trip.has_started(book.now) and not trip.cancelled)}

    def trip_sheet(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            viewer = self._who(book, caller)
            trip = self._trip(trip_id)
            if not viewer.organiser and trip.leader_id != viewer.id:
                raise organisers_only()
            return {"text": sheet_text(self.record, trip, self.settings, viewer)}

    def set_leader(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            trip = self._trip(trip_id)
            if "member_id" not in body:
                raise bad_request("Please give the member who will lead, or null for no leader.", "member_id_required")
            wanted = body["member_id"]
            if wanted is not None and (isinstance(wanted, bool) or not isinstance(wanted, int)):
                raise bad_request("The leader must be given by member number, or null for no leader.", "member_id_bad")
            self._intend(book, organiser, "cleared the leader of a trip" if wanted is None
                         else "named the leader of a trip",
                         member=self.record.member(wanted) if wanted is not None else None, trip=trip)
            if trip.cancelled:
                raise Refusal(409, "This trip has been cancelled, so its leader cannot be changed.", "trip_cancelled")
            if trip.has_started(book.now):
                raise Refusal(409, "This trip has already started, so its leader cannot be changed.", "trip_started")
            if wanted is not None and not trip.is_going(wanted):
                raise Refusal(409, "The leader must be someone who is going on the trip.", "leader_not_going")
            if wanted == trip.leader_id:
                return {}
            before = self.record.member(trip.leader_id) if trip.leader_id is not None else None
            trip.leader_id = wanted
            if wanted is None:
                self._did(book, organiser, "cleared the leader of a trip", member=before, trip=trip)
                return {}
            leader = self.record.member(wanted)
            if leader.id != organiser.id:
                book.rows.append(Entry(audit.LEADER_NAMED, leader.id, trip.id))
            self._did(book, organiser, "named the leader of a trip", member=leader, trip=trip)
            return {}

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
            repeat = self._repeat(body)
            first = self._build_trip(book, organiser, body, 0, None)
            self.record.trips[first.id] = first  # its number is taken before the next one is made
            if repeat is None:
                self._log(book, organiser, "created a trip", trip=first)
                return {"id": first.id}
            every, times = repeat
            zone = ZoneInfo(first.timezone) if first.timezone else self.settings.zone
            local = first.starts_at.astimezone(zone)
            made = [first]
            first.series = first.id
            for number in range(1, times):
                days = every * number
                moved = datetime.combine(local.date() + timedelta(days=days), local.time().replace(tzinfo=None),
                                         tzinfo=zone)
                one = self._build_trip(book, organiser, body, days, moved.astimezone(first.starts_at.tzinfo))
                one.series = first.id
                self.record.trips[one.id] = one
                made.append(one)
            for one in made:
                self._log(book, organiser, "created a trip", trip=one)
            return {"id": first.id, "ids": [one.id for one in made]}

    @staticmethod
    def _repeat(body: dict):
        value = body.get("repeat")
        if value is None:
            return None
        if not isinstance(value, dict):
            raise bad_request("The repeat must give every_days and times.", "repeat_bad")
        every, times = value.get("every_days"), value.get("times")
        for number, low, high in ((every, 1, 366), (times, 2, 52)):
            if isinstance(number, bool) or not isinstance(number, int) or not low <= number <= high:
                raise bad_request("A repeat needs every_days from 1 to 366 and times from 2 to 52.", "repeat_bad")
        return every, times

    def _build_trip(self, book, organiser, body: dict, days: int, starts_at) -> Trip:
        """One new trip from a request; `days` moves on the dates the request names."""
        def later(day):
            if day is checks.MISSING or day is None or not days:
                return _given(day)
            return (date.fromisoformat(day) + timedelta(days=days)).isoformat()
        trip = Trip(
            id=self.record.next_trip_id(),
            title=self._title(body, required=True),
            starts_at=checks.time(body, "starts_at", "start time") if starts_at is None else starts_at,
            places=checks.whole_number(body, "places", "number of places"),
            created_by=organiser.id,
            contacts=[organiser.id],
            meeting_point=checks.meeting_point(body) or "",
            places_kept=self._kept(body),
            reserve_limit=_given(checks.reserve_limit(body)),
            grade=_given(checks.grade(body)),
            distance_km=_given(checks.distance_km(body)),
            kit=checks.kit(body) if "kit" in body else [],
            answers_by=later(questions.answers_by(body)),
            deposit_pence=_given(self._deposit(book, body)),
            deposit_by=later(checks.deposit_by(body)),
            needs_at_least=_given(checks.needs_at_least(body)),
            decide_by=later(checks.decide_by(body)),
            opens_on=later(checks.opens_on(body)),
            budget_pence=_given(self._budget(book, body)),
            timezone=checks.timezone(body),
            cancel_if_short=bool(_given(checks.cancel_if_short(body))),
            leader_extra=bool(_given(checks.leader_extra(body))),
            days=_given(checks.days(body)) or 1,
            duties=[dict(item, done_by=[]) for item in _given(checks.duties(body)) or []],
            needs_trips=checks.whole_number(body, "needs_trips", "number of walks needed", required=False) or 0,
            needs_trips_grade=_given(checks.needs_trips_grade(body)),
        )
        asked = questions.read(body)
        if asked is not questions.MISSING:
            questions.install(trip, asked)
        return trip

    def _kept(self, body: dict, places: int | None = None) -> int:
        """Places to keep back (0 when not given); never more than the trip's places."""
        kept = checks.whole_number(body, "places_kept", "number of places to keep back", required=False) or 0
        if places is None:
            places = body.get("places")
        if kept > places:
            raise bad_request("The places kept back cannot be more than the trip's places.", "places_kept_bad")
        return kept

    def _budget(self, book, body: dict):
        """The trip's budget per person in pence, None for none, or MISSING when the request does not say."""
        if "budget" not in body:
            return checks.MISSING
        if body["budget"] is None:
            return None
        return self._timetable(book)._money({"amount": body["budget"]}, True)["amount_pence"]

    def _deposit(self, book, body: dict):
        """The trip's deposit in pence, None for none, or MISSING when the request does not say."""
        if "deposit" not in body:
            return checks.MISSING
        if body["deposit"] is None:
            return None
        return self._timetable(book)._money({"amount": body["deposit"]}, True)["amount_pence"]

    def copy_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            old = self._trip(trip_id)
            starts_at = checks.time(body, "starts_at", "start time")
            if starts_at <= book.now:
                raise bad_request("The new trip must start in the future.", "start_in_past")
            extras = body.get("with", [])
            if (not isinstance(extras, list)
                    or any(not isinstance(item, str) or item not in ("rooms", "meals", "arrangements")
                            for item in extras)):
                raise bad_request('The things to copy must be a list holding "rooms", "meals", "arrangements" '
                                  'or any of them.', "with_bad")
            arranged = "arrangements" in extras
            move_dates = body.get("dates", True)
            if not isinstance(move_dates, bool):
                raise bad_request("Whether the dates come along must be true or false.", "dates_bad")
            trip = Trip(id=self.record.next_trip_id(), title=old.title, starts_at=starts_at, places=old.places,
                        created_by=organiser.id, contacts=list(old.contacts), meeting_point=old.meeting_point,
                        reserve_limit=old.reserve_limit, grade=old.grade, distance_km=old.distance_km)
            trip.timezone = old.timezone
            trip.needs_trips, trip.needs_trips_grade = old.needs_trips, old.needs_trips_grade
            trip.days = old.days
            if arranged:     # the arrangements come along only when asked for; the walk itself always does
                trip.kit = [dict(item) for item in old.kit]
                trip.questions, trip.next_question_id = questions.copy(old)
                trip.deposit_pence = old.deposit_pence
                trip.places_kept = old.places_kept
                trip.needs_at_least, trip.cancel_if_short = old.needs_at_least, old.cancel_if_short
                trip.duties = [{"name": item["name"], "people": item["people"], "done_by": []}
                               for item in old.duties]
                trip.budget_pence = old.budget_pence
                trip.leader_extra = old.leader_extra
            moved = {}
            if arranged and move_dates:
                zone = self.settings.zone
                days = (starts_at.astimezone(zone).date() - old.starts_at.astimezone(zone).date()).days
                today = book.now.astimezone(zone).date()
                for key in COPIED_DATES:
                    if getattr(old, key) is None:
                        continue
                    day = date.fromisoformat(getattr(old, key)) + timedelta(days=days)
                    moved[key] = day.isoformat() if day >= today else None
                    setattr(trip, key, moved[key])
            self.record.trips[trip.id] = trip
            if "rooms" in extras and old.hut is not None:
                trip.hut = Hut(rooms=[Room.from_dict(room.to_dict()) for room in old.hut.rooms])
            plan = self.record.meal_plans.get(old.id)
            if "meals" in extras and plan is not None and plan.meals:
                kept = TripMeals()
                for meal in plan.meals:
                    fresh = Meal.from_dict(meal.to_dict())
                    fresh.id, fresh.date, fresh.cook, fresh.shopper, fresh.skipped = kept.next_id, None, None, None, []
                    kept.next_id += 1
                    kept.meals.append(fresh)
                self.record.meal_plans[trip.id] = kept
            self._log(book, organiser, "copied a trip", trip=trip)
            left_out = [name for name, was_set in (
                ("kit", bool(old.kit)), ("questions", bool(old.questions)), ("deposit", old.deposit_pence is not None),
                ("places_kept", bool(old.places_kept)), ("needs_at_least", old.needs_at_least is not None),
                ("cancel_if_short", old.cancel_if_short), ("duties", bool(old.duties)),
                ("budget", old.budget_pence is not None), ("leader_extra", old.leader_extra),
                *((key, getattr(old, key) is not None) for key in COPIED_DATES))
                if was_set and not _came_along(trip, name)]
            return {"id": trip.id, "dates": moved, "left_out": left_out}

    def cancel_trip(self, caller: Caller, trip_id: int, body: dict | None = None) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            trip = self._trip(trip_id)
            body = body or {}
            if "series" in body and body["series"] != "rest":
                raise bad_request('Only "rest" may be asked of a series.', "series_bad")
            doomed = [trip]
            if "series" in body and trip.series is not None:
                doomed += sorted((one for one in self.record.trips.values()
                                  if one.series == trip.series and one.id != trip.id
                                  and (one.starts_at, one.id) > (trip.starts_at, trip.id)
                                  and not one.has_started(book.now)), key=lambda one: (one.starts_at, one.id))
            for one in doomed:
                if not one.cancelled:
                    book.lock(one)
                    self._log(book, organiser, "cancelled a trip", trip=one)
            return {}

    def restore_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            trip = self._trip(trip_id)
            if trip.cancelled:
                if trip.has_started(book.now):
                    raise Refusal(409, "This trip has already started, so it cannot be put back on.",
                                  "trip_started")
                book.unlock(trip)
                self._log(book, organiser, "restored a trip", trip=trip)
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

    def read_log(self, caller: Caller, query: dict | None = None) -> dict:
        with self._work() as book:
            self._organiser(book, caller)
            wanted = None
            given = (query or {}).get("trip_id")
            if given:
                if not re.fullmatch(r"-?[0-9]+", given[0]):
                    raise bad_request("The trip must be given by its number.", "trip_id_bad")
                wanted = int(given[0])
            refused = (query or {}).get("refused")
            if refused and refused[0] not in ("0", "1"):
                raise bad_request("Refused must be 1 or 0.", "refused_bad")
            if refused is not None and not refused:
                raise bad_request("Refused must be 1 or 0.", "refused_bad")
            return {"log": [{"own": False, "refused": None, **entry} for entry in self.record.log
                            if (wanted is None or entry.get("trip_id") == wanted)
                            and (not refused or (refused[0] == "1") == (entry.get("refused") is not None))]}

    def mail_failures(self, caller: Caller) -> dict:
        with self._work() as book:
            self._organiser(book, caller)
            return {"failures": list(self.record.mail_failures)}

    def _log(self, book: DayBook, by: Member, action: str, member: Member | None = None,
             trip: Trip | None = None, own: bool = False) -> None:
        """what somebody did, to whom and when."""
        self.record.log.append({
            "at": write_time(book.now),
            "by": by.email,
            "action": action,
            "member": member.email if member else None,
            "trip_id": trip.id if trip else None,
            "own": own,
            "refused": None,
        })

    def _intend(self, book: DayBook, by: Member, action: str, member: Member | None = None,
                trip: Trip | None = None) -> None:
        """Say what a call of Change 31 or later will add to the log, so that a refusal (409) can add it too."""
        book.intent = {"by": by.email, "action": action, "member": member.email if member else None,
                       "trip_id": trip.id if trip else None,
                       "own": member is not None and member.id == by.id}

    def _did(self, book: DayBook, by: Member, action: str, member: Member | None = None,
             trip: Trip | None = None) -> None:
        """What a call of Change 31 or later did (whoever made it): `own` when `by` did it for themselves."""
        self._log(book, by, action, member, trip, own=member is not None and member.id == by.id)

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

    def list_costs(self, caller: Caller, trip_id: int, query: dict | None = None) -> dict:
        with self._work() as book:
            viewer = self._who(book, caller)
            wanted = (query or {}).get("category")
            return self._timetable(book).slots(self._trip(trip_id), viewer, wanted[0] if wanted else None)

    def read_cost_log(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            self._organiser(book, caller)
            return self._timetable(book).history(self._trip(trip_id))

    def settlement(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            viewer = self._who(book, caller)
            return self._timetable(book).overview(self._trip(trip_id), viewer)

    def settle_costs(self, caller: Caller, trip_id: int, body: dict | None = None) -> dict:
        body = body or {}
        with self._work() as book:
            organiser = self._organiser(book, caller)
            trip = self._trip(trip_id)
            pay_by = body.get("pay_by")
            if "pay_by" in body:
                pay_by = day(pay_by)
                if pay_by is None:
                    raise bad_request("The date to pay by must be a day written like 2027-05-01.", "date_bad")
            if self._timetable(book).publish(trip, pay_by):
                self._log(book, organiser, "settled the costs of a trip", trip=trip)
            return {}

    def mark_paid(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as book:
            by = self._who(book, caller)
            self._timetable(book).mark_payment(self._trip(trip_id), by, body)
            return {}

    def reopen_costs(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as book:
            organiser = self._organiser(book, caller)
            trip = self._trip(trip_id)
            if self._timetable(book).rewind(trip):
                self._log(book, organiser, "reopened the costs of a trip", trip=trip)
            return {}
