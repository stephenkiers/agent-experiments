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
from .zones import zone_of
from .clock import club_time_text, write_time
from .membership import active_organiser, same_address
from .meal_words import MEAL_KINDS
from .notices import Notice
from .records import ClubRecord, Trip
from .settings import ClubSettings, StartupProblem
from .wording import Wording

ROOM_AND_MEAL_KINDS = set(MEAL_KINDS) | {tell.ROOM_TOLD, tell.ROOM_MOVED}
NO_REPLY ="no-reply@club.example"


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
        return letters

    def send_all(self, record: ClubRecord, letters: list[dict], now: datetime) -> None:
        for letter in letters:
            try:
                self.deliver(letter)
            except Exception as problem:
                record.mail_failures.append({"at": write_time(now), "error": str(problem) or type(problem).__name__,
                                             "message": letter})

    # ----- composing ----------------------------------------------------------------------------

    def _letters_for(self, record: ClubRecord, notice: Notice, now: datetime) -> list[dict]:
        trip = record.trips.get(notice.trip_id) if notice.trip_id is not None else None
        reply_to = self.reply_to(record, trip)
        if notice.kind == tell.LOGIN:
            return [self._letter(notice.kind, notice.address, reply_to, notice.details)]
        if notice.kind == tell.EMPTY_PLACE or notice.to_contacts:
            details = dict(notice.details)
            if notice.kind == tell.PAY_LATE_CONTACTS:
                person = record.member(notice.member_id)
                if person is None or trip is None:
                    return []
                details["person"] = person.name
            if notice.kind == tell.NO_BED:
                person = record.member(notice.member_id)
                if person is None or trip is None:
                    return []
                details["person"] = person.name
            notice = Notice(notice.kind, None, notice.trip_id, details)
            letters = []
            for address in dict.fromkeys(reply_to):
                reader = self._member_at(record, address)
                fields = self._trip_fields(record, trip, notice, reader)
                fields["name"] = reader.name if reader else ""
                letters.append(self._letter(notice.kind, address, reply_to, fields))
            return letters
        member = record.member(notice.member_id)
        if member is None:
            return []
        if (trip is not None and notice.kind in ROOM_AND_MEAL_KINDS and not trip.is_going(member.id)
                and trip.waiting_position(member.id) is not None and member.id not in trip.contacts):
            return []  # someone only waiting hears nothing about rooms or meals
        fields = {"name": member.name, **self._trip_fields(record, trip, notice, member)}
        return [self._letter(notice.kind, member.email, reply_to, fields)]

    def _letter(self, kind: str, to: str, reply_to: list[str], fields: dict) -> dict:
        fields = {"club_name": self.settings.club_name, "signed": self.settings.club_name, "name": "",
                  **fields}
        subject, body = self.wording.write(kind, fields)
        return {"to": to, "subject": subject, "body": body, "kind": kind, "reply_to": reply_to}

    @staticmethod
    def _member_at(record: ClubRecord, address: str):
        for member in record.members.values():
            if member.active and same_address(member.email) == same_address(address):
                return member
        return None

    def _trip_fields(self, record: ClubRecord, trip: Trip | None, notice: Notice, member=None) -> dict:
        if trip is None:
            return dict(notice.details)
        zone = zone_of(member, self.settings.zone)
        own = member.timezone if member is not None else None

        def stamp(moment: datetime) -> str:
            text = club_time_text(moment, zone)
            return f"{text} ({own})" if own else text

        fields = {
            "trip_title": trip.title,
            "trip_time": stamp(trip.starts_at),
            "free_places": trip.free_places(),
            "waiting_count": len(trip.waiting),
            "signed": self._signature(record, trip, member),
        }
        for key, value in notice.details.items():
            fields[key] = stamp(value) if isinstance(value, datetime) else value
        return fields

    def _signature(self, record: ClubRecord, trip: Trip, reader=None) -> str:
        full = reader is None or reader.organiser
        names = [organiser.name if full else organiser.short_name for organiser in self._contacts(record, trip)]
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
