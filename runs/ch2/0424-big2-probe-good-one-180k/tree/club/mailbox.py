"""The mail each member has had: kept 90 days of 24 hours, so "I never got it" can be answered."""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .clock import read_time, write_time
from .membership import addresses_for_mail, same_address
from .records import ClubRecord

KEPT_FOR = timedelta(days=90)


def forget_old(record: ClubRecord, now: datetime) -> None:
    kept = [m for m in record.mailbox if read_time(m["at"]) + KEPT_FOR > now]
    if len(kept) != len(record.mailbox):
        record.mailbox = kept


def keep(record: ClubRecord, letters: list[dict], results: list[bool], now: datetime) -> None:
    """One entry per member and mail, however many of their addresses it went to."""
    by_address = {}
    for member in record.members.values():
        for address in addresses_for_mail(member):
            by_address.setdefault(same_address(address), member)
    entries: dict[tuple, dict] = {}
    for letter, sent in zip(letters, results):
        if letter["kind"] == tell.LOGIN:
            continue
        member = by_address.get(same_address(letter["to"]))
        if member is None:
            continue
        key = (member.id, letter["kind"], letter["subject"], letter["body"])
        entry = entries.get(key)
        if entry is None:
            record.mail_serial += 1
            entry = {"id": record.mail_serial, "member_id": member.id, "at": write_time(now),
                     "kind": letter["kind"], "trip_id": getattr(letter, "trip_id", None), "subject": letter["subject"],
                     "body": letter["body"], "sent": False, "reply_to": list(letter.get("reply_to", []))}
            entries[key] = entry
            record.mailbox.append(entry)
        entry["sent"] = entry["sent"] or sent


def view(entry: dict) -> dict:
    return {key: entry[key] for key in ("id", "at", "kind", "trip_id", "subject", "body", "sent")}


def of_member(record: ClubRecord, member_id: int, kind: str | None, trip_id: int | None) -> list[dict]:
    found = [m for m in record.mailbox if m["member_id"] == member_id
             and (kind is None or m["kind"] == kind) and (trip_id is None or m["trip_id"] == trip_id)]
    return [view(m) for m in sorted(found, key=lambda m: m["id"], reverse=True)]
