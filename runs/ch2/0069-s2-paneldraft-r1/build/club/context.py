"""What every operation needs: one transaction, one "now", one set of settings."""
import json
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from . import clock


@dataclass
class Context:
    db: object          # sqlite3 connection, inside a transaction
    now: float
    settings: dict

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def local(self, seconds):
        return datetime.fromtimestamp(seconds, ZoneInfo(self.settings["timezone"]))

    def short_time(self, seconds):
        return self.local(seconds).strftime("%Y-%m-%d %H:%M")

    def long_time(self, seconds):
        moment = self.local(seconds)
        return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"

    def record(self, actor, action, trip_id=None, member_id=None, **details):
        """Add to the history. Keep names and addresses out of details, so erasing works."""
        self.run(
            "INSERT INTO log (at, actor_id, action, trip_id, member_id, details) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            self.now, actor["id"] if actor else None, action, trip_id, member_id,
            json.dumps(details))


class Store:
    def __init__(self, database, clock_, config):
        self.database = database
        self.clock = clock_
        self.config = config

    @contextmanager
    def begin(self):
        with self.database.transaction() as connection:
            yield Context(connection, self.clock.now(), self.config.get())


def history(ctx, trip_id=None, member_id=None):
    rows = ctx.all(
        "SELECT log.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title "
        "FROM log LEFT JOIN members a ON a.id = log.actor_id "
        "LEFT JOIN members m ON m.id = log.member_id "
        "LEFT JOIN trips t ON t.id = log.trip_id "
        "WHERE (?1 IS NULL OR log.trip_id = ?1) AND (?2 IS NULL OR log.member_id = ?2) "
        "ORDER BY log.id", trip_id, member_id)
    return [{
        "id": row["id"], "at": clock.iso(row["at"]), "at_local": ctx.short_time(row["at"]),
        "actor_id": row["actor_id"], "actor_name": row["actor_name"], "action": row["action"],
        "trip_id": row["trip_id"], "trip_title": row["trip_title"],
        "member_id": row["member_id"], "member_name": row["member_name"],
        "details": json.loads(row["details"]),
    } for row in rows]
