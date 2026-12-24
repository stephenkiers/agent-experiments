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
from .membership import active_organiser
from .notices import Notice
from .records import ClubRecord, Member, Trip
from .settings import ClubSettings, StartupProblem
from .trip_sheet import sheet_text
from .wording import Wording
from .zones import zone_of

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
        if notice.member_id is None:  # to the trip's contacts, one mail each
            return [self._letter(notice.kind, address, reply_to, self._fields(record, trip, notice, member))
                    for member, address in self.contact_recipients(record, trip)]
        member = record.member(notice.member_id)
        if member is None or self._only_waiting(trip, member, notice):
            return []
        return [self._letter(notice.kind, member.email, reply_to, self._fields(record, trip, notice, member))]

    def _only_waiting(self, trip: Trip | None, member: Member, notice: Notice) -> bool:
        """Someone on the waiting list hears nothing about the rooms or meals, unless they are a contact."""
        return (trip is not None and notice.kind in tell.ABOUT_ROOMS_OR_MEALS
                and trip.waiting_position(member.id) is not None and not trip.is_going(member.id)
                and member.id not in trip.contacts)

    def _letter(self, kind: str, to: str, reply_to: list[str], fields: dict) -> dict:
        fields = {"club_name": self.settings.club_name, "signed": self.settings.club_name, "name": "",
                  **fields}
        subject, body = self.wording.write(kind, fields)
        return {"to": to, "subject": subject, "body": body, "kind": kind, "reply_to": reply_to}

    def _fields(self, record: ClubRecord, trip: Trip | None, notice: Notice, member: Member | None) -> dict:
        fields = {"name": member.name if member else "", **self._trip_fields(record, trip, notice, member)}
        if notice.kind == tell.TRIP_SHEET and trip is not None:
            fields["sheet"] = sheet_text(record, trip, self.settings, member)
        return fields

    def body_for(self, record: ClubRecord, notice: Notice, member: Member | None) -> str:
        """The body of the mail this notice would make for `member`, as it reads now."""
        trip = record.trips.get(notice.trip_id) if notice.trip_id is not None else None
        letter = self._letter(notice.kind, member.email if member else "", self.reply_to(record, trip),
                              self._fields(record, trip, notice, member))
        return letter["body"]

    def _trip_fields(self, record: ClubRecord, trip: Trip | None, notice: Notice,
                     member: Member | None = None) -> dict:
        if trip is None:
            return dict(notice.details)
        zone = zone_of(member, self.settings)
        label = member.timezone if member is not None and member.timezone else None
        fields = {
            "trip_title": trip.title,
            "trip_time": club_time_text(trip.starts_at, zone, label),
            "free_places": trip.free_places(),
            "waiting_count": len(trip.waiting),
            "signed": self._signature(record, trip, member),
        }
        for key, value in notice.details.items():
            fields[key] = club_time_text(value, zone, label) if isinstance(value, datetime) else value
        return fields

    def _signature(self, record: ClubRecord, trip: Trip, reader: Member | None = None) -> str:
        names = [organiser.name_for(reader) for organiser in self._contacts(record, trip)]
        return " and ".join(names) if names else self.settings.club_name

    # ----- who replies are sent to -------------------------------------------------------

    def contact_recipients(self, record: ClubRecord, trip: Trip | None) -> list[tuple[Member | None, str]]:
        """Each of the trip's contacts who is still an organiser; failing that the club contact, or
        the first organiser."""
        if trip is not None:
            found = [(organiser, organiser.email) for organiser in self._contacts(record, trip)]
            if found:
                return found
        if self.settings.club_contact:
            return [(None, self.settings.club_contact)]
        return [(None, self.first_organiser)] if self.first_organiser else []

    def reply_to(self, record: ClubRecord, trip: Trip | None) -> list[str]:
        return [address for _, address in self.contact_recipients(record, trip)]

    def _contacts(self, record: ClubRecord, trip: Trip) -> list:
        found = [active_organiser(record, member_id) for member_id in trip.contacts]
        return [organiser for organiser in found if organiser]
