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
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from . import notices as tell
from .records import write_time
from .zones import time_text
from .notices import Notice
from .records import ClubRecord, Trip
from .settings import ClubSettings, StartupProblem
from .trip_sheet import sheet_text
from .wording import Wording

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

    def send_letters(self, record: ClubRecord, notices: list[Notice], now: datetime) -> list[dict]:
        letters = []
        for notice in notices:
            letters.extend(self._letters_for(record, notice, now))
        return letters

    def letters_for_digest(self, record: ClubRecord, notices: list[Notice], now: datetime) -> list[dict]:
        """Members who chose a daily digest get one mail with everything instead of one each."""
        digest = DigestPost(self, record, now)
        letters = []
        for notice in notices:
            member = record.member(notice.member_id) if notice.member_id is not None else None
            if member is not None and getattr(member, "digest", False) and notice.kind != tell.LOGIN:
                digest.add(member.id, notice)
            else:
                letters.extend(self._letters_for(record, notice, now))
        return letters + digest.letters()

    def queue_letters(self, record: ClubRecord, letters: list[dict], now: datetime) -> None:
        for letter in letters:
            try:
                self.deliver(letter)
            except Exception as problem:
                record.mail_failures.append({"at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "error": str(problem) or type(problem).__name__,
                                             "message": letter})

    # ----- composing ----------------------------------------------------------------------------

    def _letters_for(self, record: ClubRecord, notice: Notice, now: datetime) -> list[dict]:
        trip = record.trips.get(notice.trip_id) if notice.trip_id is not None else None
        reply_to = self.reply_to(record, trip)
        if notice.kind == tell.LOGIN:
            return [self._letter(notice.kind, notice.address, reply_to, notice.details)]
        if notice.member_id is None:  # for the trip's contacts, one mail each
            return [self._letter(notice.kind, address, reply_to,
                                 {"name": contact.name if contact else "",
                                  **self._fields(record, trip, notice, contact)})
                    for address, contact in self.contact_recipients(record, trip)]
        member = record.member(notice.member_id)
        if member is None:
            return []
        if (trip is not None and notice.kind in tell.NOT_FOR_WAITING_LIST
                and not trip.is_going(member.id) and trip.waiting_position(member.id) is not None
                and member.id not in trip.contacts):
            return []  # someone only waiting is not bothered with a trip's rooms and meals
        fields = {"name": member.name, **self._fields(record, trip, notice, member)}
        return [self._letter(notice.kind, member.email, reply_to, fields)]

    def _letter(self, kind: str, to: str, reply_to: list[str], fields: dict) -> dict:
        fields = {"club_name": self.settings.club_name, "signed": self.settings.club_name, "name": "",
                  **fields}
        subject, body = self.wording.write(kind, fields)
        return {"to": to, "subject": subject, "body": body, "kind": kind, "reply_to": reply_to}

    def _fields(self, record: ClubRecord, trip: Trip | None, notice: Notice, reader: Member | None) -> dict:
        """What the wording of a mail may use, with times as `reader` (a member, or None) reads them."""
        if trip is None:
            return dict(notice.details)
        fields = {
            "trip_title": trip.title,
            "trip_time": time_text(trip.starts_at, reader, self.settings),
            "free_places": trip.free_places(),
            "waiting_count": len(trip.waiting),
            "signed": self._signature(record, trip, reader),
        }
        if notice.kind == tell.TRIP_SHEET:
            fields["sheet"] = sheet_text(record, trip, self.settings)
        for key, value in notice.details.items():
            if isinstance(value, datetime):
                value = time_text(value, reader, self.settings)
            fields[key] = value
        return fields

    def preview(self, record: ClubRecord, notice: Notice, reader: Member) -> dict:
        """The mail `notice` would be, as `reader` would be sent it, without sending anything."""
        trip = record.trips.get(notice.trip_id) if notice.trip_id is not None else None
        return self._letter(notice.kind, reader.email, self.reply_to(record, trip),
                            {"name": reader.name, **self._fields(record, trip, notice, reader)})

    def _signature(self, record: ClubRecord, trip: Trip, reader: Member | None = None) -> str:
        """The organisers who sign: in full for an organiser, in short form for anyone else."""
        full = reader is not None and reader.organiser
        names = [organiser.name if full else organiser.short_name for organiser in self._contacts(record, trip)]
        return " and ".join(names) if names else self.settings.club_name

    # ----- who replies are sent to -------------------------------------------------------

    def contact_recipients(self, record: ClubRecord, trip: Trip | None) -> list[tuple[str, Member | None]]:
        """Who hears what is meant for a trip's contacts: those still organisers in the club, else
        the club contact, else the first organiser."""
        if trip is not None:
            found = self._contacts(record, trip)
            if found:
                return [(organiser.email, organiser) for organiser in found]
        if self.settings.club_contact:
            return [(self.settings.club_contact, self._member_with(record, self.settings.club_contact))]
        if self.first_organiser:
            return [(self.first_organiser, self._member_with(record, self.first_organiser))]
        return []

    @staticmethod
    def _member_with(record: ClubRecord, address: str) -> Member | None:
        wanted = address.strip().lower()
        return next((m for m in record.members.values() if m.active and m.email.strip().lower() == wanted), None)

    # ----- who replies are sent to -------------------------------------------------------

    def reply_to(self, record: ClubRecord, trip: Trip | None) -> list[str]:
        return [address for address, _ in self.contact_recipients(record, trip)]

    def _contacts(self, record: ClubRecord, trip: Trip) -> list:
        from .office import active_organiser
        found = [active_organiser(record, member_id) for member_id in trip.contacts]
        return [organiser for organiser in found if organiser]


class DigestPost:
    """Gathers a day's notices for one member into a single mail (`kind` "digest")."""

    SUBJECT = "Your news from $club_name"

    def __init__(self, post: Post, record: ClubRecord, now: datetime):
        self.post = post
        self.record = record
        self.now = now
        self._waiting: dict[int, list[Notice]] = {}

    def add(self, member_id: int, notice: Notice) -> None:
        self._waiting.setdefault(member_id, []).append(notice)

    def letters(self) -> list[dict]:
        letters = []
        for member_id, notices in sorted(self._waiting.items()):
            member = self.record.member(member_id)
            if member is None or not member.active:
                continue
            sections = []
            for notice in notices:
                for letter in self.post._letters_for(self.record, notice, self.now):
                    sections.append(letter["subject"] + "\n" + "-" * len(letter["subject"]) + "\n" +
                                    _strip_greeting(letter["body"]))
            if not sections:
                continue
            fields = {"club_name": self.post.settings.club_name, "name": member.name}
            subject = self.SUBJECT.replace("$club_name", fields["club_name"])
            body = f"Hello {member.name},\n\n" + "\n\n".join(sections) + f"\n\n{fields['club_name']}\n"
            letters.append({"to": member.email, "subject": subject, "body": body, "kind": "digest",
                            "reply_to": self.post.reply_to(self.record, None)})
        self._waiting.clear()
        return letters


def _strip_greeting(body: str) -> str:
    first, _, rest = body.partition("\n\n")
    return rest if first.startswith("Hello") else body
