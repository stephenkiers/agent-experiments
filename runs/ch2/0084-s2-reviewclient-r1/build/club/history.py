"""What organisers read at GET /log."""

from __future__ import annotations

import dataclasses

from . import times
from .app import Unit
from .models import LogEntry


def _entry_view(unit: Unit, entry: LogEntry) -> dict[str, object]:
    entry_view = dataclasses.asdict(entry)
    entry_view["actor_name"] = entry.actor_name or "automatic"
    entry_view["at_local"] = times.local_short(times.parse(entry.at), unit.settings.zone)
    return entry_view


def page(unit: Unit, trip_id: int | None, member_id: int | None, limit: int,
         offset: int) -> tuple[list[dict[str, object]], bool]:
    """The latest `limit` entries after skipping `offset` newer ones, oldest first, and
    whether there are older ones still. Raises sqlite3.Error."""
    newest_first = unit.store.log_page(trip_id, member_id, limit + 1, offset)
    entries = [_entry_view(unit, entry) for entry in reversed(newest_first[:limit])]
    return entries, len(newest_first) > limit
