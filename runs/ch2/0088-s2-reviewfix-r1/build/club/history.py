"""Reading the record of who did what. Entries are written with Work.log()."""
from __future__ import annotations

from typing import Any

from . import clock
from .context import Work


def entries(work: Work, trip_id: int | None = None,
            member_id: int | None = None) -> list[dict[str, Any]]:
    """Oldest first. Raises sqlite3.Error."""
    return [{
        "id": entry.id, "at": clock.iso(entry.at), "at_local": work.when(entry.at),
        "actor_id": entry.actor_id, "actor_name": entry.actor_name,
        "action": entry.action.value,
        "trip_id": entry.trip_id, "trip_title": entry.trip_title,
        "member_id": entry.member_id, "member_name": entry.member_name,
        "detail": entry.detail,
    } for entry in work.db.log_entries(trip_id, member_id)]
