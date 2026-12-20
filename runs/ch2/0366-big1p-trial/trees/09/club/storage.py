"""Keeping the club's records on disk and bringing them in from an export.

Every save writes a whole new file and swaps it in (write, fsync, rename), so a server killed at
any moment restarts with either the old state or the new one, never half of each.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .access import AccessRecord
from .records import ClubRecord
from .settings import StartupProblem
from .zones import is_known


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
        record = ClubRecord.from_dict(data)
        for member in record.members.values():
            if member.timezone is not None and not is_known(member.timezone):
                raise ValueError(f"unknown time zone {member.timezone}")
        return record
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as problem:
        raise StartupProblem(f"The import file {path} is not a club export we can read ({problem}).")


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
