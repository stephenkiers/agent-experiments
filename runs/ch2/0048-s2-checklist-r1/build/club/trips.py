"""Creating, changing, cancelling and showing trips."""
from . import bookings, clock, fields, mail
from .errors import Refused


def get(ctx, trip_id):
    trip = ctx.db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if not trip:
        raise Refused(404, "No such trip.")
    return trip


def _future(ctx, value) -> int:
    starts_at = fields.moment(value, "starts_at")
    if starts_at <= ctx.now:
        raise Refused(400, "starts_at must be in the future")
    return starts_at


# How to check each field an organiser may send.
_FIELDS = {
    "title": lambda ctx, v: fields.text(v, "title"),
    "starts_at": _future,
    "places": lambda ctx, v: fields.whole_number(v, "places"),
    "meeting_point": lambda ctx, v: fields.text(v, "meeting_point", required=False),
    "description": lambda ctx, v: fields.text(v, "description", limit=2000, required=False),
}


def _contact_ids(ctx, value):
    if not isinstance(value, list) or not value or any(type(v) is not int for v in value):
        raise Refused(400, "contacts must be a list of organisers' member ids")
    for member_id in value:
        if not ctx.db.execute("SELECT 1 FROM members WHERE id = ? AND active AND organiser",
                              (member_id,)).fetchone():
            raise Refused(400, f"Member {member_id} is not an organiser.")
    return set(value)


def _set_contacts(ctx, trip_id, member_ids):
    ctx.db.execute("DELETE FROM trip_contacts WHERE trip_id = ?", (trip_id,))
    ctx.db.executemany("INSERT INTO trip_contacts VALUES (?, ?)",
                       [(trip_id, member_id) for member_id in member_ids])


def create(ctx, organiser, body) -> int:
    for name in ("title", "starts_at", "places"):
        if name not in body:
            raise Refused(400, f"{name} is required")
    values = {name: check(ctx, body[name]) for name, check in _FIELDS.items() if name in body}
    contact_ids = (_contact_ids(ctx, body["contacts"]) if "contacts" in body
                   else {organiser["id"]})
    # Column names come from _FIELDS, never from the request.
    trip_id = ctx.db.execute(
        f"INSERT INTO trips ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
        list(values.values())).lastrowid
    _set_contacts(ctx, trip_id, contact_ids)
    return trip_id


def change(ctx, trip_id, body):
    trip = get(ctx, trip_id)
    unknown = set(body) - set(_FIELDS) - {"contacts"}
    if unknown:
        raise Refused(400, f"Cannot change: {', '.join(sorted(unknown))}")
    if trip["cancelled"]:
        raise Refused(409, "A cancelled trip cannot be changed. Create a new one instead.")
    if ctx.now >= trip["starts_at"] and {"starts_at", "places"} & set(body):
        raise Refused(409, "This trip has already started.")
    values = {name: _FIELDS[name](ctx, body[name]) for name in _FIELDS if name in body}
    values = {name: value for name, value in values.items() if value != trip[name]}
    contact_ids = _contact_ids(ctx, body["contacts"]) if "contacts" in body else None

    if contact_ids:
        _set_contacts(ctx, trip_id, contact_ids)
    if values:
        ctx.db.execute(f"UPDATE trips SET {', '.join(f'{n} = ?' for n in values)} WHERE id = ?",
                       [*values.values(), trip_id])
    new = get(ctx, trip_id)

    # People are told about what affects turning up; not about places or description.
    news = []
    if "title" in values:
        news.append(f"Name: was \"{trip['title']}\"")
    if "starts_at" in values:
        news.append(f"Date and time: was {clock.spoken(trip['starts_at'], ctx.config.timezone)}")
    if "meeting_point" in values:
        news.append(f"Meeting point: was {trip['meeting_point'] or 'not set'}")
    if news and ctx.now < new["starts_at"]:
        for member in _booked_members(ctx, trip_id):
            mail.trip_changed(ctx, member, new, news)

    bookings.settle(ctx, new)
    bookings.send_reminders(ctx, new)


def cancel(ctx, trip_id):
    trip = get(ctx, trip_id)
    bookings.check_open(ctx, trip)
    ctx.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for member in _booked_members(ctx, trip_id):
        mail.trip_cancelled(ctx, member, trip)


def _booked_members(ctx, trip_id):
    """Everyone signed up or waiting."""
    return ctx.db.execute(
        "SELECT m.* FROM bookings b JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND m.active ORDER BY b.id", (trip_id,)).fetchall()


def summary(ctx, trip, viewer) -> dict:
    zone = ctx.config.timezone
    booking = bookings.find(ctx, trip["id"], viewer["id"])
    yours = None
    if booking:
        yours = bookings.status_of(ctx, booking)
        yours["guest_name"] = booking["guest_name"]
        yours["can_accept"] = bool(
            booking["offered"] and not trip["cancelled"] and ctx.now < trip["starts_at"]
            and bookings.size(booking) <= bookings.free_places(ctx, trip))
    name = (lambda n: n) if viewer["organiser"] else mail.short_name
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": clock.utc_text(trip["starts_at"]),
        "starts_at_local": clock.local_text(trip["starts_at"], zone),
        "places": trip["places"],
        "places_taken": bookings.places_taken(ctx, trip["id"]),
        "meeting_point": trip["meeting_point"],
        "description": trip["description"],
        "cancelled": bool(trip["cancelled"]),
        "contacts": [{"member_id": c["id"], "name": name(c["name"])}
                     for c in mail.contacts(ctx, trip["id"])],
        "your_booking": yours,
    }


def listing(ctx, viewer, include_past) -> list:
    rows = ctx.db.execute("SELECT * FROM trips WHERE starts_at > ? OR ? ORDER BY starts_at, id",
                          (ctx.now, include_past)).fetchall()
    return [summary(ctx, trip, viewer) for trip in rows]


def detail(ctx, trip_id, viewer) -> dict:
    trip = get(ctx, trip_id)
    result = summary(ctx, trip, viewer)
    rows = ctx.db.execute(
        "SELECT b.member_id, b.status, b.guest_name, m.name, m.phone FROM bookings b "
        "JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id",
        (trip_id,)).fetchall()
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [
                {"member_id": r["member_id"], "name": r["name"], "phone": r["phone"],
                 **({"guest_name": r["guest_name"]} if r["guest_name"] else {})}
                for r in rows if r["status"] == status]
    elif result["your_booking"] and result["your_booking"]["status"] == "going":
        # Other members: first name and initial only, never phone numbers.
        others = []
        for r in rows:
            if r["status"] == "going" and r["member_id"] != viewer["id"]:
                others.append({"name": mail.short_name(r["name"])})
                if r["guest_name"]:
                    others.append({"name": mail.short_name(r["guest_name"]), "guest": True})
        result["going"] = others
    return result
