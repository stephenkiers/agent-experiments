"""The post: turns notices into plain-text mail and delivers it.

Delivery is swappable: by default each mail is one JSON file in `DATA_DIR/outbox/`; with
`MAIL_SENDER` set, that module's `send(message)` gets every mail instead. A mail that cannot be
sent never fails the action: it is kept in the club's list of failed mail.
"""

from __future__ import annotations

import importlib
import itertools
import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import joining_note, mailbox, notices as tell
from .clock import club_time_text, trip_time_text, write_time
from .meal_words import MEAL_KINDS
from .membership import active_organiser, addresses_for_mail, same_address
from .notices import Notice
from zoneinfo import ZoneInfo

from .records import ClubRecord, Member, Trip
from .settings import ClubSettings, StartupProblem
from .wording import Wording

WAITING_SILENT = (tell.ROOM_TOLD, tell.ROOM_MOVED, *MEAL_KINDS)
NO_REPLY = "no-reply@club.example"
SENT_ON_LINE = "Sent to you because the trip's only contact did this."


def _walk_line(trip: Trip) -> str:
    """`Walk: hard, 14.5 km` and a blank line, or nothing for a trip with neither detail."""
    parts = []
    if trip.grade:
        parts.append(trip.grade)
    if trip.distance_km is not None:
        parts.append(f"{trip.distance_km:g} km")
    return f"Walk: {', '.join(parts)}\n\n" if parts else ""


class Letter(dict):
    """A mail as delivered; `trip_id` says which trip it was about and is not part of the mail."""

    trip_id: int | None = None


class OutboxFolder:
    """Writes each mail as one JSON file; names are unique and sort in the order mail was sent."""

    def __init__(self, folder: Path):
        self.folder = folder
        self._counter = itertools.count(1)
        self._last_stamp = 0
        self._guard = threading.Lock()

    def send(self, message: dict) -> None:
        name = self._next_name(message["kind"])
        os.makedirs(self.folder, exist_ok=True)
        draft = self.folder / f".{name}.part"
        with open(draft, "w", encoding="utf-8") as file:
            json.dump(message, file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(draft, self.folder / name)

    def _next_name(self, kind: str) -> str:
        with self._guard:
            self._last_stamp = max(time.time_ns(), self._last_stamp + 1)
            return f"{self._last_stamp:020d}-{next(self._counter):06d}-{kind}.json"


def choose_delivery(data_dir: Path, mail_sender: str | None) -> Callable[[dict], None]:
    if not mail_sender:
        return OutboxFolder(data_dir / "outbox").send
    try:
        module = importlib.import_module(mail_sender)
    except Exception:
        raise StartupProblem(f"The mail sender module {mail_sender} could not be loaded.")
    if not callable(getattr(module, "send", None)):
        raise StartupProblem(f"The mail sender module {mail_sender} has no send function.")
    return module.send


class Post:
    def __init__(self, wording: Wording, settings: ClubSettings, first_organiser: str | None,
                 deliver: Callable[[dict], None]):
        self.wording = wording
        self.settings = settings
        self.first_organiser = first_organiser
        self.deliver = deliver

    def write_letters(self, record: ClubRecord, notices: list[Notice], now: datetime,
                      doer: int | None = None) -> list[dict]:
        """`doer` is the member whose call this was: they get no mail of the kinds a call causes."""
        letters = []
        own = record.member(doer) if doer is not None else None
        for notice in notices:
            found = self._letters_for(record, notice, now)
            if own is not None and not notice.timed:
                theirs = {same_address(a) for a in addresses_for_mail(own)}
                if notice.kind in tell.NOT_TO_THE_DOER and notice.kind in tell.TO_CONTACTS:
                    found = [letter for letter in found if same_address(letter["to"]) not in theirs]
                    if self._doer_is_only_contact(record, notice, own):
                        found = self._sent_on(record, notice, theirs)
                elif notice.kind in tell.OWN_COPY_KINDS and not own.own_copies:
                    found = [letter for letter in found if same_address(letter["to"]) not in theirs]
            for letter in found:
                letter.trip_id = notice.trip_id
            letters.extend(found)
        return letters

    def _doer_is_only_contact(self, record: ClubRecord, notice: Notice, doer: Member) -> bool:
        trip = record.trips.get(notice.trip_id) if notice.trip_id is not None else None
        if trip is None or notice.kind not in tell.TO_CONTACTS:
            return False
        contacts = self._contacts(record, trip)
        return bool(contacts) and all(c.id == doer.id for c in contacts)

    def _sent_on(self, record: ClubRecord, notice: Notice, theirs: set[str]) -> list[dict]:
        """The mail the only contact made happen goes to the club contact, or else the first organiser."""
        trip = record.trips[notice.trip_id]
        if self.settings.club_contact:
            addresses, who = [self.settings.club_contact], None
        elif self.first_organiser:
            who = next((m for m in record.members.values()
                        if m.active and same_address(m.email) == same_address(self.first_organiser)), None)
            addresses = addresses_for_mail(who) if who else [self.first_organiser]
        else:
            return []
        if any(same_address(a) in theirs for a in addresses):
            return []
        reply_to = [addresses[0]]
        letters = []
        for address in addresses:
            letter = self._letter(notice.kind, address, reply_to, self._trip_fields(record, trip, notice, who))
            if notice.kind != tell.LOW_STARS:
                body = letter["body"]
                letter["body"] = (body.rstrip("\n") + "\n\n" + SENT_ON_LINE
                                  + ("\n" if body.endswith("\n") else ""))
            letters.append(letter)
        return letters

    def send_all(self, record: ClubRecord, letters: list[dict], now: datetime, keep: bool = True) -> list[bool]:
        results = []
        for letter in letters:
            try:
                self.deliver(letter)
                results.append(True)
            except Exception as problem:
                results.append(False)
                record.mail_failures.append({"at": write_time(now), "error": str(problem) or type(problem).__name__,
                                             "message": letter})
        if keep:
            mailbox.keep(record, letters, results, now)
        return results

    # ----- composing ----------------------------------------------------------------------------

    def _letters_for(self, record: ClubRecord, notice: Notice, now: datetime) -> list[dict]:
        trip = record.trips.get(notice.trip_id) if notice.trip_id is not None else None
        reply_to = self.reply_to(record, trip)
        if notice.kind == tell.LOGIN:
            return [self._letter(notice.kind, notice.address, reply_to, notice.details)]
        if notice.kind in tell.TO_CONTACTS:
            by_address = {m.email: m for m in record.members.values()}
            letters = []
            for address in reply_to:
                who = by_address.get(address)
                where = [address]
                if who is not None and not (self.settings.club_contact
                                            and same_address(address) == same_address(self.settings.club_contact)):
                    where = addresses_for_mail(who)
                letters += [self._letter(notice.kind, to, reply_to, self._trip_fields(record, trip, notice, who))
                            for to in where]
            return letters
        member = record.member(notice.member_id)
        if member is None or member.forgotten:
            return []
        if (trip is not None and notice.kind in WAITING_SILENT and trip.waiting_position(member.id) is not None
                and not trip.is_going(member.id) and member.id not in trip.contacts):
            return []  # someone only waiting hears nothing about rooms or meals, unless a contact
        fields = {"name": member.name, **self._trip_fields(record, trip, notice, member)}
        if notice.kind == tell.JOINING_NOTE and trip is not None:
            fields["note"] = joining_note.text(record, trip, member, self.settings)
        return [self._letter(notice.kind, to, reply_to, fields) for to in addresses_for_mail(member)]

    def _letter(self, kind: str, to: str, reply_to: list[str], fields: dict) -> dict:
        fields = {"club_name": self.settings.club_name, "signed": self.settings.club_name, "name": "",
                  "lost_line": "", "again_line": "", "missing_lines": "", "kit_lines": "", **fields}
        subject, body = self.wording.write(kind, fields)
        return Letter({"to": to, "subject": subject, "body": body, "kind": kind, "reply_to": reply_to})

    def _trip_fields(self, record: ClubRecord, trip: Trip | None, notice: Notice,
                     member: Member | None = None) -> dict:
        if trip is None:
            return dict(notice.details)
        zone = self.settings.zone
        label = ""
        if member is not None and member.timezone:
            zone = ZoneInfo(member.timezone)
            label = f" ({member.timezone})"
        fields = {
            "trip_title": trip.title,
            "trip_time": "".join(trip_time_text(trip, trip.starts_at, zone, label)),
            "free_places": trip.free_places(),
            "waiting_count": len(trip.waiting),
            "signed": self._signature(record, trip),
            "walk_line": _walk_line(trip),
        }
        for key, value in notice.details.items():
            if key == "new_trip_timezone":
                continue
            if key == "new_trip_time" and notice.details.get("new_trip_timezone"):
                value = club_time_text(value, ZoneInfo(notice.details["new_trip_timezone"])) \
                    + f" ({notice.details['new_trip_timezone']})"
                fields[key] = value
                continue
            fields[key] = "".join(trip_time_text(trip, value, zone, label)) if isinstance(value, datetime) else value
        return fields

    def _signature(self, record: ClubRecord, trip: Trip) -> str:
        names = [organiser.name for organiser in self._contacts(record, trip)]
        return " and ".join(names) if names else self.settings.club_name

    # ----- who replies are sent to -------------------------------------------------------

    def reply_to(self, record: ClubRecord, trip: Trip | None) -> list[str]:
        if trip is not None:
            addresses = [organiser.email for organiser in self._contacts(record, trip)]
            if addresses:
                return addresses
        if self.settings.club_contact:
            return [self.settings.club_contact]
        return [self.first_organiser] if self.first_organiser else []

    def _contacts(self, record: ClubRecord, trip: Trip) -> list:
        found = [active_organiser(record, member_id) for member_id in trip.contacts]
        return [organiser for organiser in found if organiser]
