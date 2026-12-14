"""The record organisers read at GET /log. Names are looked up as it is read."""
import json

from . import clock


def entries(ctx):
    def person(member_id):
        if member_id is None:
            return None
        return {"id": member_id, "name": ctx.member(member_id)["name"]}

    titles = {t["id"]: t["title"] for t in ctx.all("SELECT id, title FROM trips")}
    return [{
        "at": clock.iso(row["at"]),
        "at_local": ctx.local(row["at"]),
        "action": row["action"],
        "actor": person(row["actor_id"]),  # null: done by the service itself
        "member": person(row["member_id"]),
        "trip_id": row["trip_id"],
        "trip_title": titles.get(row["trip_id"]),
        "details": json.loads(row["details"]),
    } for row in ctx.all("SELECT * FROM log ORDER BY id")]
