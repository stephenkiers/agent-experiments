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
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from typing import Callable

from . import notices as tell
from .clock import club_time_text, member_zone, read_time, write_time
from .meal_words import MEAL_KINDS, MENU
from .membership import (active_organiser, addresses_of, current_address, find_member_by_any_address,
                         same_address)
from .notices import Notice
from .joining_note import note_fields
from .missing import missing_text
from .menu_text import menu_body
from .privacy import without_contacts
from .records import ClubRecord, Member, Trip
from .settings import ClubSettings, StartupProblem
from .trip_sheet import sheet_fields
from .wording import Wording

NO_REPLY = "no-reply@club.example"
ROOM_AND_MEAL_KINDS = (tell.ROOM_TOLD, tell.ROOM_MOVED, *MEAL_KINDS)


KEPT_FOR = timedelta(days=90)


class Letter(dict):
    """A mail as it is delivered; `owner` (the member it is to, if any) and `group` stay out of what is sent."""

    owner: int | None = None
    group: int = 0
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

    def write_letters(self, record: ClubRecord, notices: list[Notice], now: datetime) -> list[dict]:
        letters = []
        for number, notice in enumerate(notices):
            for letter in self._letters_for(record, notice, now):
                letter.group = number
                letters.append(letter)
        return letters

    def send_all(self, record: ClubRecord, letters: list[dict], now: datetime) -> None:
        entries: dict[tuple[int, int], dict] = {}
        for letter in letters:
            delivered = self._deliver(record, letter, now)
            owner = getattr(letter, "owner", None)
            if owner is None or letter["kind"] == tell.LOGIN:
                continue
            key = (owner, letter.group)
            entry = entries.get(key)
            if entry is None:  # one mail to a member, however many of their addresses it went to
                record.mail_seq += 1
                entry = entries[key] = {
                    "id": record.mail_seq, "member_id": owner, "at": write_time(now), "kind": letter["kind"],
                    "trip_id": letter.trip_id, "subject": letter["subject"], "body": letter["body"],
                    "sent": False, "reply_to": list(letter["reply_to"])}
                record.mailbox.append(entry)
            entry["sent"] = entry["sent"] or delivered

    def _deliver(self, record: ClubRecord, letter: dict, now: datetime) -> bool:
        try:
            self.deliver(letter)
            return True
        except Exception as problem:
            record.mail_failures.append({"at": write_time(now), "error": str(problem) or type(problem).__name__,
                                         "message": letter})
            return False

    def send_again(self, record: ClubRecord, entry: dict, member: Member, now: datetime) -> None:
        """Mail a kept mail to the member once more; the list keeps it as it was, but for `sent`."""
        sent = False
        for address in addresses_of(member):
            letter = {"to": address, "subject": entry["subject"], "body": entry["body"], "kind": entry["kind"],
                      "reply_to": list(entry.get("reply_to", []))}
            sent = self._deliver(record, letter, now) or sent
        if sent:
            entry["sent"] = True

    @staticmethod
    def forget_old_mail(record: ClubRecord, now: datetime) -> None:
        """Mail is kept for 90 days of 24 hours from when it was written."""
        if record.mailbox:
            record.mailbox = [item for item in record.mailbox if now - read_time(item["at"]) < KEPT_FOR]

    # ----- composing ----------------------------------------------------------------------------

    def _letters_for(self, record: ClubRecord, notice: Notice, now: datetime) -> list[dict]:
        trip = record.trips.get(notice.trip_id) if notice.trip_id is not None else None
        reply_to = self.reply_to(record, trip)
        if notice.kind == tell.LOGIN:
            return [self._letter(record, notice.kind, notice.address, reply_to, notice.details)]
        letters = self._letters_made(record, notice, trip, reply_to, now)
        for letter in letters:
            letter.trip_id = notice.trip_id
        return letters

    def _letters_made(self, record: ClubRecord, notice: Notice, trip: Trip | None, reply_to: list[str],
                      now: datetime) -> list[Letter]:
        if notice.to_contacts:
            return self._letters_to_contacts(record, trip, notice, reply_to)
        member = record.member(notice.member_id)
        if member is None or self._kept_from_waiting(trip, notice):
            return []
        if notice.by is not None and notice.by == member.id and not member.own_copies:
            return []  # this member asked not to be mailed about what they do themselves
        fields = {"name": member.shown_name, "doer": "An organiser has", "yourself": "you",
                  **self._trip_fields(record, trip, notice, member)}
        if notice.kind == tell.JOINING_NOTE:
            fields.update(note_fields(record, trip, member, lambda moment: self._time_text(moment, member, trip)))
        if notice.kind == tell.MISSING:
            fields["missing_lines"] = missing_text(record, self.settings, trip, member.id, now)
            if not fields["missing_lines"]:
                return []
        if notice.kind == MENU:
            fields["menu"] = self.menu_text(record, trip, member, now, notice.details.get("menu_text"))
        letters = [self._letter(record, notice.kind, address, reply_to, fields) for address in addresses_of(member)]
        for letter in letters:
            letter.owner = member.id
        return letters

    def _letters_to_contacts(self, record: ClubRecord, trip: Trip, notice: Notice,
                             contacts: list[str]) -> list[dict]:
        """One mail for each contact, and one for `member_id` if that is someone else."""
        causer = record.member(notice.by) if notice.kind in tell.NOT_TO_CAUSER else None
        organisers = self._contacts(record, trip)
        if not organisers and notice.kind != tell.MESSAGE:
            causer = None  # no contact left: the club hears of it, whoever made the call
        # When the only contact (still an organiser) caused it, the club hears of it in their place.
        sent_on = causer is not None and bool(organisers) and all(o.id == causer.id for o in organisers)
        if sent_on:
            contacts = self.reply_to(record, None)
        # The club contact is an address and not a member: it is mailed once, and only it.
        is_members = (bool(organisers) and not sent_on) or not self.settings.club_contact
        addresses = []
        for address in contacts:
            addresses.append(address)
            member = find_member_by_any_address(record, address) if is_members else None
            if member is not None:
                addresses.extend(addresses_of(member))
        if causer is not None:  # nobody is mailed about what they did themselves, and nobody takes their place
            theirs = {same_address(a) for a in addresses_of(causer)}
            addresses = [a for a in addresses if same_address(a) not in theirs]
        extra = record.member(notice.member_id)
        extra_addresses: set[str] = set()
        if extra is not None and extra.active and extra is not causer:
            extra_addresses = {same_address(a) for a in addresses_of(extra)}
            present = {same_address(a) for a in addresses}
            addresses = [a for a in addresses_of(extra) if same_address(a) not in present] + addresses
        seen: set[str] = set()
        addresses = [a for a in addresses if not (same_address(a) in seen or seen.add(same_address(a)))]
        letters = []
        for address in addresses:
            reader = find_member_by_any_address(record, address)
            fields = {"name": reader.shown_name if reader else "", **self._trip_fields(record, trip, notice, reader)}
            person = record.member(notice.details.get("person_id"))
            if person is not None:
                fields["person"] = person.shown_name
            if notice.kind == tell.TRIP_SHEET:
                fields.update(sheet_fields(record, trip, self.settings))
            if sent_on:
                fields["signed"] = self.settings.club_name
            letter = self._letter(record, notice.kind, address, contacts, fields)
            if sent_on and notice.kind in tell.SENT_ON_WITH_LINE:
                letter["body"] = letter["body"].rstrip("\n") + "\n" + tell.SENT_ON_LINE
            if reader is not None and (is_members or same_address(address) in extra_addresses):
                letter.owner = reader.id  # the club contact, a plain address, has no mail of its own
            letters.append(letter)
        return letters

    def trip_sheet_text(self, record: ClubRecord, trip: Trip, reader: Member) -> str:
        """The body the trip sheet mail would have now, if sent to this reader."""
        fields = sheet_fields(record, trip, self.settings, reader)
        return self._letter(record, tell.TRIP_SHEET, reader.email, [], fields)["body"]

    def menu_text(self, record: ClubRecord, trip: Trip, reader: Member, now: datetime,
                  text: str | None = None) -> str:
        """The menu as this reader would be mailed it now, with the organiser's `text` first if given."""
        return menu_body(record, trip, reader, self.settings, now, lambda moment: self._time_text(moment, reader), text)

    def menu_mail_text(self, record: ClubRecord, trip: Trip, reader: Member, now: datetime) -> str:
        """The body of the menu mail itself (the wording is the club's own), without any text."""
        fields = {"name": reader.shown_name, **self._trip_fields(record, trip, Notice(MENU), reader),
                  "menu": self.menu_text(record, trip, reader, now)}
        return self._letter(record, MENU, reader.email, [], fields)["body"]

    def joining_note_text(self, record: ClubRecord, trip: Trip, reader: Member) -> str:
        """The body the joining note would have now, if sent to this reader."""
        fields = {"name": reader.shown_name, **self._trip_fields(record, trip, Notice(tell.JOINING_NOTE), reader),
                  **note_fields(record, trip, reader, lambda moment: self._time_text(moment, reader, trip))}
        return self._letter(record, tell.JOINING_NOTE, reader.email, [], fields)["body"]

    def _kept_from_waiting(self, trip: Trip | None, notice: Notice) -> bool:
        """Someone only waiting hears nothing of rooms or meals, unless they are a trip contact."""
        return (notice.kind in ROOM_AND_MEAL_KINDS and trip is not None
                and trip.waiting_position(notice.member_id) is not None
                and notice.member_id not in trip.contacts)

    def _letter(self, record: ClubRecord, kind: str, to: str, reply_to: list[str], fields: dict) -> dict:
        fields = {"club_name": self.settings.club_name, "signed": self.settings.club_name, "name": "",
                  **fields}
        fields = without_contacts(fields, record.members.values(), to)
        subject, body = self.wording.write(kind, fields)
        if kind == tell.TRIP_SHEET and fields.get("kit_line"):
            body = body.rstrip("\n") + "\n" + fields["kit_line"]  # last line, whatever the template says
        if kind == tell.TRIP_SHEET and fields.get("duty_lines"):
            body = body.rstrip("\n") + "\n" + fields["duty_lines"]  # after the kit, if any
        if kind == tell.JOINING_NOTE and fields.get("duties_line"):
            body = body.rstrip("\n") + "\n" + fields["duties_line"]
        return Letter({"to": to, "subject": subject, "body": body, "kind": kind, "reply_to": reply_to})

    def _time_text(self, moment: datetime, reader: Member | None, trip: Trip | None = None) -> str:
        """In the reader's own zone, named, when they have one; otherwise in the club's.

        A time that belongs to a trip (when it starts, when a car leaves for it) with a time zone of
        its own is written by the clock there, named, whatever the reader's zone.
        """
        if trip is not None and trip.timezone:
            return f"{club_time_text(moment, ZoneInfo(trip.timezone))} ({trip.timezone})"
        own = reader.timezone if reader else None
        text = club_time_text(moment, member_zone(own, self.settings.zone))
        return f"{text} ({own})" if own else text

    def _trip_fields(self, record: ClubRecord, trip: Trip | None, notice: Notice,
                     reader: Member | None) -> dict:
        if trip is None:
            return dict(notice.details)
        fields = {
            "trip_title": trip.title,
            "trip_time": self._time_text(trip.starts_at, reader, trip),
            "free_places": trip.free_places(),
            "waiting_count": len(trip.waiting),
            "signed": self._signature(record, trip, reader),
            "walk_line": _walk_line(trip),
        }
        sender = record.member(notice.details.get("sender_id"))
        if notice.kind == tell.MESSAGE:
            fields["sender"] = sender.name_seen_by(reader) if sender else "Former member"
        if notice.kind == tell.BOARD:
            writer = record.member(notice.details.get("sender_id"))
            fields["writer"] = writer.name_seen_by(reader) if writer else "Former member"
        rider = record.member(notice.details.get("rider_id"))
        if notice.kind == tell.CAR_RIDER:
            fields["rider"] = rider.name_seen_by(reader) if rider else "Former member"
        if notice.kind in (tell.PLACE_GIVEN, tell.PLACE_TAKEN_OVER):
            other = record.member(notice.details.get("person_id"))
            fields["person"] = other.shown_name if other else "Former member"
        for key, value in notice.details.items():
            if isinstance(value, datetime):
                owner = record.trips.get(notice.details.get("other_id")) if key == "other_time" else (
                    trip if key == "car_time" else None)
                value = self._time_text(value, reader, owner)
            fields[key] = value
        return fields

    def _signature(self, record: ClubRecord, trip: Trip, reader: Member | None) -> str:
        names = [organiser.name_seen_by(reader) for organiser in self._contacts(record, trip)]
        return " and ".join(names) if names else self.settings.club_name

    # ----- who replies are sent to -------------------------------------------------------

    def reply_to(self, record: ClubRecord, trip: Trip | None) -> list[str]:
        if trip is not None:
            addresses = [organiser.email for organiser in self._contacts(record, trip)]
            if addresses:
                return addresses
        if self.settings.club_contact:
            return [self.settings.club_contact]
        return [current_address(record, self.first_organiser)] if self.first_organiser else []

    def _contacts(self, record: ClubRecord, trip: Trip) -> list:
        found = [active_organiser(record, member_id) for member_id in trip.contacts]
        return [organiser for organiser in found if organiser]


def _walk_line(trip: Trip) -> str:
    """`Walk: hard, 14.5 km` (with its blank line after), or nothing for a trip with neither."""
    parts = [trip.grade] if trip.grade else []
    if trip.distance_km is not None:
        parts.append(f"{trip.distance_km:g} km")
    return f"Walk: {', '.join(parts)}\n\n" if parts else ""
