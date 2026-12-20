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

from . import notices as tell
from .clock import club_time_text, write_time
from .meal_words import MEAL_KINDS
from .membership import active_organiser, find_member_by_address, member_formerly_at, same_address
from .notices import Notice
from .privacy import without_others_contacts
from .records import ClubRecord, Member, Trip
from .settings import ClubSettings, StartupProblem
from .trip_sheet import sheet_fields
from .wording import Wording
from .zones import member_zone

NO_REPLY = "no-reply@club.example"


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

    def write_letters(self, record: ClubRecord, notices: list[Notice], now: datetime) -> list[dict]:
        letters = []
        for notice in notices:
            letters.extend(self._letters_for(record, notice, now))
        return [without_others_contacts(record, letter) for letter in letters]

    def send_all(self, record: ClubRecord, letters: list[dict], now: datetime) -> None:
        for letter in letters:
            try:
                self.deliver(letter)
            except Exception as problem:
                record.mail_failures.append({"at": write_time(now), "error": str(problem) or type(problem).__name__,
                                             "message": letter})

    def sheet_text(self, record: ClubRecord, trip: Trip, reader: Member) -> str:
        """The body the trip sheet mail would have now, if it went to this reader."""
        letter = self._sheet_letter(record, trip, reader.email, reader, [])
        return without_others_contacts(record, letter)["body"]

    def _sheet_letter(self, record: ClubRecord, trip: Trip, to: str, reader: Member | None,
                           reply_to: list[str]) -> dict:
        notice = Notice(tell.TRIP_SHEET, None, trip.id)
        fields = {**self._trip_fields(record, trip, notice, reader), **sheet_fields(record, trip)}
        return self._letter(notice.kind, to, reply_to, fields)

    # ----- composing ----------------------------------------------------------------------------

    def _letters_for(self, record: ClubRecord, notice: Notice, now: datetime) -> list[dict]:
        trip = record.trips.get(notice.trip_id) if notice.trip_id is not None else None
        reply_to = self.reply_to(record, trip)
        if notice.kind == tell.LOGIN:
            return [self._letter(notice.kind, notice.address, reply_to, notice.details)]
        if notice.kind == tell.EMPTY_PLACE:
            return [self._letter(notice.kind, address, reply_to,
                                 self._trip_fields(record, trip, notice, find_member_by_address(record, address)))
                    for address in reply_to]
        if notice.kind == tell.TRIP_SHEET:
            return [self._sheet_letter(record, trip, address, find_member_by_address(record, address), reply_to)
                    for address in reply_to]
        if notice.member_id is None:
            return self._letters_to_contacts(record, trip, notice, reply_to)
        member = record.member(notice.member_id)
        if member is None or self._kept_from_waiting(record, trip, notice.kind, member):
            return []
        fields = {"name": member.name, **self._trip_fields(record, trip, notice, member)}
        return [self._letter(notice.kind, member.email, reply_to, fields)]

    def _letters_to_contacts(self, record: ClubRecord, trip: Trip, notice: Notice,
                             reply_to: list[str]) -> list[dict]:
        """One mail each to the contacts (or who stands in for them), and to `also`, none twice."""
        readers = {}
        also = record.member(notice.also) if notice.also is not None else None
        if also and also.active and not self._kept_from_waiting(record, trip, notice.kind, also):
            readers[same_address(also.email)] = (also.email, also)
        for address in reply_to:
            readers.setdefault(same_address(address), (address, find_member_by_address(record, address)))
        return [self._letter(notice.kind, address, reply_to,
                             {"name": member.name if member else "organiser",
                              **self._trip_fields(record, trip, notice, member)})
                for address, member in readers.values()]

    def _kept_from_waiting(self, record: ClubRecord, trip: Trip | None, kind: str, member: Member) -> bool:
        """Rooms and meals are no business of someone only waiting, unless they are a trip contact."""
        if trip is None or kind not in (tell.ROOM_TOLD, tell.ROOM_MOVED, *MEAL_KINDS):
            return False
        return trip.waiting_position(member.id) is not None and member not in self._contacts(record, trip)

    def _letter(self, kind: str, to: str, reply_to: list[str], fields: dict) -> dict:
        fields = {"club_name": self.settings.club_name, "signed": self.settings.club_name, "name": "",
                  **fields}
        subject, body = self.wording.write(kind, fields)
        return {"to": to, "subject": subject, "body": body, "kind": kind, "reply_to": reply_to}

    def _trip_fields(self, record: ClubRecord, trip: Trip | None, notice: Notice,
                     reader: Member | None) -> dict:
        if trip is None:
            return dict(notice.details)
        fields = {
            "trip_title": trip.title,
            "trip_time": self._time_text(trip.starts_at, reader),
            "free_places": trip.free_places(),
            "waiting_count": len(trip.waiting),
            "signed": self._signature(record, trip, reader),
        }
        for key, value in notice.details.items():
            fields[key] = self._time_text(value, reader) if isinstance(value, datetime) else value
        return fields

    def _time_text(self, moment: datetime, reader: Member | None) -> str:
        """In the reader's own zone, which is then named; else in the club's."""
        text = club_time_text(moment, member_zone(reader, self.settings))
        if reader is not None and reader.timezone:
            return f"{text} ({reader.timezone})"
        return text

    def _signature(self, record: ClubRecord, trip: Trip, reader: Member | None) -> str:
        """The contacts' names, in full only when an organiser is reading."""
        full = reader is not None and reader.organiser
        names = [organiser.name if full else organiser.short_name
                 for organiser in self._contacts(record, trip)]
        return " and ".join(names) if names else self.settings.club_name

    # ----- who replies are sent to -------------------------------------------------------

    def reply_to(self, record: ClubRecord, trip: Trip | None) -> list[str]:
        if trip is not None:
            addresses = [organiser.email for organiser in self._contacts(record, trip)]
            if addresses:
                return addresses
        if self.settings.club_contact:
            return [self.settings.club_contact]
        if not self.first_organiser:
            return []
        moved = member_formerly_at(record, self.first_organiser)
        return [moved.email if moved else self.first_organiser]

    def _contacts(self, record: ClubRecord, trip: Trip) -> list:
        found = [active_organiser(record, member_id) for member_id in trip.contacts]
        return [organiser for organiser in found if organiser]
