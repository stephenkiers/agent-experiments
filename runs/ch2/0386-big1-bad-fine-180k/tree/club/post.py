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
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from . import notices as tell
from .records import member_time_text, write_time
from .notices import Notice
from .meal_words import MEAL_KINDS
from .records import ClubRecord, Trip
from .settings import ClubSettings, StartupProblem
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


ROOM_AND_MEAL_KINDS = (tell.ROOM_TOLD, tell.ROOM_MOVED) + MEAL_KINDS


def _waiting_only(trip: Trip, member_id: int) -> bool:
    """On the waiting list, not going, and not one of the trip's contacts."""
    return (member_id not in trip.contacts
            and not any(b.member_id == member_id for b in trip.going)
            and any(b.member_id == member_id for b in trip.waiting))


class Post:
    def __init__(self, wording: Wording, settings: ClubSettings, first_organiser: str | None,
                 deliver: Callable[[dict], None]):
        self.wording = wording
        self.settings = settings
        self.first_organiser = first_organiser
        self.deliver = deliver

    def send_letters(self, record: ClubRecord, notices: list[Notice], now: datetime) -> list[dict]:
        letters = []
        for notice in self.expand_contacts(record, notices):
            letters.extend(self._letters_for(record, notice, now))
        return letters

    def expand_contacts(self, record: ClubRecord, notices: list[Notice]) -> list[Notice]:
        """A notice to a trip's contacts becomes one notice each for those who are still organisers;
        with none left, one to the club contact, else to the first organiser."""
        plain = [(n.kind, n.member_id, n.trip_id, n.details) for n in notices if not n.to_contacts]
        out = []
        for notice in notices:
            if not notice.to_contacts:
                out.append(notice)
                continue
            trip = record.trips.get(notice.trip_id) if notice.trip_id is not None else None
            contacts = self._contacts(record, trip) if trip is not None else []
            if contacts:
                for organiser in contacts:
                    if (notice.kind, organiser.id, notice.trip_id, notice.details) in plain:
                        continue  # already told in their own right
                    out.append(Notice(notice.kind, organiser.id, notice.trip_id, dict(notice.details)))
                continue
            address = self.settings.club_contact or self.first_organiser
            if address:
                out.append(Notice(notice.kind, None, notice.trip_id, dict(notice.details), address=address))
        return out

    def letters_for_digest(self, record: ClubRecord, notices: list[Notice], now: datetime) -> list[dict]:
        """Members who chose a daily digest get one mail with everything instead of one each."""
        digest = DigestPost(self, record, now)
        letters = []
        for notice in self.expand_contacts(record, notices):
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
        reply_to = []
        if trip is not None:
            reply_to = [organiser.email for organiser in self._contacts(record, trip)]
        if not reply_to:
            if self.settings.club_contact:
                reply_to = [self.settings.club_contact]
            elif self.first_organiser:
                reply_to = [self.first_organiser]
        if notice.kind == tell.LOGIN:
            return [self._letter(notice.kind, notice.address, reply_to, notice.details)]
        if notice.kind == tell.EMPTY_PLACE:
            return [self._letter(notice.kind, address, reply_to,
                                 self._trip_fields(record, trip, notice, self._member_at(record, address)))
                    for address in reply_to]
        if notice.member_id is None and notice.address:  # the fallback for a trip with no contact left
            fields = {"name": "organiser", **self._trip_fields(record, trip, notice, self._member_at(record, notice.address))}
            return [self._letter(notice.kind, notice.address, reply_to, fields)]
        member = record.member(notice.member_id)
        if member is None:
            return []
        if trip is not None and _waiting_only(trip, member.id) and (
                notice.kind in ROOM_AND_MEAL_KINDS):
            return []
        if trip is None:
            fields = {"name": member.name, **notice.details}
        else:
            fields = {"name": member.name, **self._trip_fields(record, trip, notice, member)}
        letter = self._letter(notice.kind, member.email, reply_to, fields)
        letter["body"] = _without_contact_details(letter["body"], record, member.id)
        return [letter]

    def _letter(self, kind: str, to: str, reply_to: list[str], fields: dict) -> dict:
        fields = {"club_name": self.settings.club_name, "signed": self.settings.club_name, "name": "",
                  **fields}
        subject, body = self.wording.write(kind, fields)
        return {"to": to, "subject": subject, "body": body, "kind": kind, "reply_to": reply_to}

    def _trip_fields(self, record: ClubRecord, trip: Trip | None, notice: Notice, member=None) -> dict:
        """The words for a trip's mail; times are written in the reader's own zone if they have one."""
        if trip is None:
            return dict(notice.details)
        zone = self.settings.zone
        fields = {
            "trip_title": trip.title,
            "trip_time": member_time_text(trip.starts_at, member, zone),
            "free_places": trip.free_places(),
            "waiting_count": len(trip.waiting),
            "signed": self._signature(record, trip, member),
        }
        for key, value in notice.details.items():
            if isinstance(value, datetime):
                value = member_time_text(value, member, zone)
            fields[key] = value
        return fields

    @staticmethod
    def _member_at(record: ClubRecord, address: str):
        for member in record.members.values():
            if member.active and member.email.strip().lower() == address.strip().lower():
                return member
        return None

    def _signature(self, record: ClubRecord, trip: Trip, reader=None) -> str:
        """The organisers who sign a mail: in full, but in short form for a reader who is no organiser."""
        short = reader is not None and not reader.organiser
        names = [organiser.short_name if short else organiser.name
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
        return [self.first_organiser] if self.first_organiser else []

    def _contacts(self, record: ClubRecord, trip: Trip) -> list:
        from .office import active_organiser
        found = [active_organiser(record, member_id) for member_id in trip.contacts]
        return [organiser for organiser in found if organiser]


def _without_contact_details(body: str, record: ClubRecord, reader_id: int) -> str:
    """No mail body gives away another member's email address or phone number."""
    for other in record.members.values():
        if other.id == reader_id:
            continue
        email = other.email.strip()
        if email:
            body = re.sub(re.escape(email), "", body, flags=re.IGNORECASE)
        phone = other.phone.strip() if other.phone else ""
        if len(phone) >= 4:
            body = re.sub(r"(?<![\w+])" + re.escape(phone) + r"(?!\w)", "", body)
    return body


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
