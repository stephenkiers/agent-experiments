"""Creating, changing, cancelling and showing trips."""
from . import audit, clock, emails, fields, reminders, roster, signups

EDITABLE = ("title", "starts_at", "places", "meeting_place", "description")


def _view(tx, trip, user):
    mine = roster.status_of(tx, trip["id"], user["id"]) or {}
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": clock.iso(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": roster.count(tx, trip["id"], "going"),
        "over_full": roster.free_places(tx, trip) < 0,
        "meeting_place": trip["meeting_place"],
        "description": trip["description"],
        "cancelled": bool(trip["cancelled"]),
        "my_status": mine.get("status"),
        "my_position": mine.get("position"),
    }


def list_trips(tx, user, query):
    """Coming trips, soonest first; with ?past=true, past ones, newest first."""
    if query.get("past") == "true":
        sql = "SELECT * FROM trips WHERE starts_at <= ? ORDER BY starts_at DESC, id DESC"
    else:
        sql = "SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id"
    return 200, {"trips": [_view(tx, row, user) for row in tx.all(sql, tx.now)]}


def get_trip(tx, user, query, trip_id):
    view = _view(tx, roster.find_trip(tx, trip_id), user)
    if user["organiser"]:
        for status in ("going", "waiting"):
            view[status] = [{"member_id": m["id"], "name": m["name"], "phone": m["phone"]}
                            for m in roster.people(tx, trip_id, status)]
    return 200, view


def create_trip(tx, user, body):
    values = {
        "title": fields.text(body, "title"),
        "starts_at": fields.future_time(body, "starts_at", tx.now),
        "places": fields.places(body),
        "meeting_place": fields.text(body, "meeting_place", required=False),
        "description": fields.long_text(body, "description"),
    }
    trip_id = tx.run(f"INSERT INTO trips ({', '.join(values)}) VALUES (?, ?, ?, ?, ?)",
                     *values.values()).lastrowid
    audit.record(tx, user, "trip_created", trip_id=trip_id, title=values["title"])
    return 201, {"id": trip_id}


def _new_values(tx, body, trip):
    """Check every field sent; return only those that are really different."""
    checks = {
        "title": lambda: fields.text(body, "title"),
        "starts_at": lambda: fields.future_time(body, "starts_at", tx.now),
        "places": lambda: fields.places(body),
        "meeting_place": lambda: fields.text(body, "meeting_place", required=False),
        "description": lambda: fields.long_text(body, "description"),
    }
    values = {name: checks[name]() for name in EDITABLE if name in body}
    return {name: value for name, value in values.items() if value != trip[name]}


def _describe(tx, before, new):
    """Lines for the email about a change. Places are not news to members."""
    zone = tx.config.zone
    lines = []
    if "title" in new:
        lines.append(f"Name: was {before['title']}, now {new['title']}")
    if "starts_at" in new:
        lines.append(f"Time: was {clock.friendly(before['starts_at'], zone)}, "
                     f"now {clock.friendly(new['starts_at'], zone)}")
    if "meeting_place" in new:
        lines.append(f"Meeting place: was {before['meeting_place'] or 'not given'}, "
                     f"now {new['meeting_place'] or 'not given'}")
    if "description" in new:
        lines.append("The description has changed.")
    return lines


def change_trip(tx, user, body, trip_id):
    before = roster.open_trip(tx, trip_id)
    fields.only(body, *EDITABLE, "note")
    note = fields.long_text(body, "note", limit=1000)
    new = _new_values(tx, body, before)
    free_before = roster.free_places(tx, before)
    for name, value in new.items():  # names come from EDITABLE, never the caller
        tx.run(f"UPDATE trips SET {name} = ? WHERE id = ?", value, trip_id)
    after = roster.find_trip(tx, trip_id)

    changes = _describe(tx, before, new)
    if changes or note:
        for member in roster.people(tx, trip_id):
            emails.changed(tx, member, after, changes, note)
    if "starts_at" in new:
        reminders.reschedule(tx, after)
    signups.fill_places(tx, trip_id, free_before)
    if new or note:
        changed = {name: [before[name], value] for name, value in new.items()}
        if "starts_at" in changed:
            changed["starts_at"] = [clock.iso(value) for value in changed["starts_at"]]
        audit.record(tx, user, "trip_changed", trip_id=trip_id, note=note, changes=changed)
    return 200, _view(tx, after, user)


def cancel_trip(tx, user, body, trip_id):
    trip = roster.open_trip(tx, trip_id)
    fields.only(body, "note")
    note = fields.long_text(body, "note", limit=1000)
    tx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    # Sign-ups are kept so organisers can still see who was expecting to come.
    for member in roster.people(tx, trip_id):
        emails.cancelled(tx, member, trip, note)
    audit.record(tx, user, "trip_cancelled", trip_id=trip_id, note=note)
    return 200, _view(tx, roster.find_trip(tx, trip_id), user)
