"""Keeping the club's records on disk and bringing them in from an export.

Every save writes a whole new file and swaps it in (write, fsync, rename), so a server killed at
any moment restarts with either the old state or the new one, never half of each.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .access import AccessRecord
from .cabin_records import Hut
from .clock import read_time
from .ledger import Cost, Ledger
from .meal_records import Diet, TripMeals
from .records import Booking, ClubRecord, Member, Offer, Trip
from .settings import StartupProblem


class Storage:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.path = data_dir / "state.json"

    def has_saved_state(self) -> bool:
        return self.path.exists()

    def load(self) -> tuple[ClubRecord, AccessRecord]:
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            return ClubRecord.from_dict(saved["club"]), AccessRecord.from_dict(saved.get("access", {}))
        except (OSError, ValueError, KeyError, TypeError) as problem:
            raise StartupProblem(f"The saved club records in {self.path} cannot be read ({problem}).")

    def save(self, record: ClubRecord, access: AccessRecord) -> None:
        state = {"club": record.to_dict(keep_reminder_marks=True), "access": access.to_dict()}
        draft = self.path.with_name("state.json.part")
        with open(draft, "w", encoding="utf-8") as file:
            json.dump(state, file)
            file.flush()
            os.fsync(file.fileno())
        os.replace(draft, self.path)
        _sync_folder(self.data_dir)


def read_export(path: Path) -> ClubRecord:
    """An export file from `GET /export`; a bad one stops the server from starting."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("members"), list):
            raise ValueError("no member list")
        return _rows_in(data)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as problem:
        raise StartupProblem(f"The import file {path} is not a club export we can read ({problem}).")


def _rows_in(data: dict) -> ClubRecord:
    record = ClubRecord()
    people, trips = [], []
    for row in data["members"]:
        people.append(Member(int(row["id"]), str(row["email"]), str(row["name"]), str(row.get("phone", "")),
                             bool(row["organiser"]), bool(row.get("active", True))))
    for row in data.get("trips", []):
        trip = Trip(int(row["id"]), str(row["title"]), read_time(row["starts_at"]), int(row["places"]),
                    int(row.get("created_by", 0)), [int(m) for m in row.get("contacts", [])])
        trip.cancelled = bool(row.get("cancelled", False))
        trip.going = [Booking(int(item["member_id"]), item.get("guest_name") or None)
                      for item in row.get("going", [])]
        trip.waiting = [Booking(int(item["member_id"]), item.get("guest_name") or None)
                        for item in row.get("waiting", [])]
        trip.offer = Offer.from_dict(row["offer"]) if row.get("offer") else None
        trip.reminded = [int(m) for m in row.get("reminded", [])]
        trip.empty_place_alert_sent = bool(row.get("empty_place_alert_sent", False))
        trip.reminder_round_done = bool(row.get("reminder_round_done", False))
        trip.hut = Hut.from_dict(row["hut"]) if row.get("hut") else None
        trips.append(trip)
    record.members = {person.id: person for person in people}
    record.trips = {trip.id: trip for trip in trips}
    record.log = list(data.get("log", []))
    record.mail_failures = list(data.get("mail_failures", []))
    record.old_waiting_positions = dict(data.get("old_waiting_positions", {}))
    for key, row in data.get("meal_plans", {}).items():
        record.meal_plans[int(key)] = TripMeals.from_dict(row)
    for key, row in data.get("diets", {}).items():
        record.diets[int(key)] = Diet(str(row.get("diet", "none")), [str(a) for a in row.get("allergies", [])],
                                      str(row.get("notes", "")))
    for key, row in data.get("ledgers", {}).items():
        costs = [Cost(int(c["id"]), str(c["description"]), int(c["amount_pence"]), int(c["paid_by"]),
                      int(c["entered_by"]), str(c["at"])) for c in row.get("costs", [])]
        record.ledgers[int(key)] = Ledger(costs, list(row.get("log", [])),
                                          [dict(item) for item in row.get("late_drops", [])],
                                          int(row.get("next_cost_id", 1)), row.get("settled"))
    return record


def _sync_folder(folder: Path) -> None:
    try:
        handle = os.open(folder, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(handle)
    except OSError:
        pass
    finally:
        os.close(handle)
