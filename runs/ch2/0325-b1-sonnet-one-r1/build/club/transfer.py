"""Taking everything out as one file, and filling a new server from it.

Login links, sessions, settings and email wording are deliberately not included.
"""
import json

from . import validate
from .clock import parse, stamp
from .db import every, one
from .errors import StartupError
from .members import FORMER, everyone


def read_log(ctx, with_ids=False):
    names = {m["id"]: m["email"] or FORMER for m in every(ctx.db, "SELECT id, email FROM members")}
    entries = []
    for row in every(ctx.db, "SELECT * FROM log ORDER BY id"):
        entry = {"at": row["at"], "by": names.get(row["by_id"]), "action": row["action"],
                 "member": names.get(row["member_id"]), "trip_id": row["trip_id"]}
        if with_ids:
            entry.update(by_id=row["by_id"], member_id=row["member_id"])
        entries.append(entry)
    return entries


def export(ctx):
    first = one(ctx.db, "SELECT value FROM meta WHERE key = 'first_organiser'")
    members = [{**m, "first_organiser": bool(first) and str(m["id"]) == first["value"]}
               for m in everyone(ctx)]
    trips = []
    for trip in every(ctx.db, "SELECT * FROM trips ORDER BY id"):
        def rows(table, extra="", *args):
            return every(ctx.db, f"SELECT * FROM {table} WHERE trip_id = ? {extra}", trip["id"], *args)

        entry = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
                 "places": trip["places"], "cancelled": bool(trip["cancelled"]),
                 "places_freed": trip["places_freed"],
                 "contacts": [r["member_id"] for r in rows("contacts", "ORDER BY member_id")],
                 "reminded": [r["member_id"] for r in rows("reminders", "ORDER BY member_id")]}
        for status in ("going", "waiting"):
            entry[status] = [{"member_id": b["member_id"], "guest_name": b["guest_name"],
                              "joined": b["seq"], "offer_sent": bool(b["offer_sent"])}
                             for b in rows("bookings", "AND status = ? ORDER BY seq", status)]
        trips.append(entry)
    unsent = every(ctx.db, "SELECT * FROM mail WHERE kind != 'login' ORDER BY id")
    failed = [{"to": m["to_addr"], "subject": m["subject"], "body": m["body"], "kind": m["kind"],
               "reply_to": json.loads(m["reply_to"]) if m["reply_to"] else None,
               "created_at": m["created_at"], "member_id": m["member_id"], "trip_id": m["trip_id"],
               "attempts": m["attempts"], "last_error": m["last_error"], "gave_up": bool(m["gave_up"])}
              for m in unsent]
    return {"format_version": 1, "members": members, "trips": trips,
            "log": read_log(ctx, with_ids=True), "mail_failures": failed}


def _insert(ctx, table, **values):
    ctx.db.execute(f"INSERT INTO {table} ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
                   tuple(values.values()))


def load(ctx, path):
    """Fill an empty database from an export. All or nothing."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
        if data["format_version"] != 1:
            raise ValueError("unknown format_version")
        _fill(ctx, data)
    except Exception as error:
        raise StartupError(f"setting IMPORT_FILE: cannot load {path}: {type(error).__name__}: {error}")


def _fill(ctx, data):
    for m in data["members"]:
        _insert(ctx, "members", id=m["id"], name=m["name"], email=m["email"],
                email_key=validate.email_key(m["email"]) if m["email"] else None,
                phone=m["phone"], organiser=m["organiser"], active=m["active"])
        if m.get("first_organiser"):
            _insert(ctx, "meta", key="first_organiser", value=str(m["id"]))
    for t in data["trips"]:
        _insert(ctx, "trips", id=t["id"], title=t["title"], starts_at=stamp(parse(t["starts_at"])),
                places=t["places"], cancelled=t["cancelled"], places_freed=t.get("places_freed", 0))
        for member_id in t["contacts"]:
            _insert(ctx, "contacts", trip_id=t["id"], member_id=member_id)
        for member_id in t.get("reminded", []):
            _insert(ctx, "reminders", trip_id=t["id"], member_id=member_id)
        for status in ("going", "waiting"):
            for position, b in enumerate(t[status]):
                _insert(ctx, "bookings", trip_id=t["id"], member_id=b["member_id"], status=status,
                        guest_name=b.get("guest_name"), seq=b.get("joined", position),
                        offer_sent=b.get("offer_sent", False))
    for e in data["log"]:
        _insert(ctx, "log", at=e["at"], by_id=e["by_id"], action=e["action"],
                member_id=e["member_id"], trip_id=e["trip_id"])
    # Old mail is kept for organisers to see, and never sent again from here.
    for m in data["mail_failures"]:
        _insert(ctx, "mail", to_addr=m["to"], subject=m["subject"], body=m["body"], kind=m["kind"],
                reply_to=json.dumps(m["reply_to"]) if m.get("reply_to") else None,
                created_at=m["created_at"], member_id=m.get("member_id"), trip_id=m.get("trip_id"),
                attempts=m["attempts"], last_error=m["last_error"], gave_up=1)
