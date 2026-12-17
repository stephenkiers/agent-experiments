"""Creating, changing, cancelling and reading trips."""

from . import actionlog, booking, reminders, trips
from .clock import iso, parse_time
from .errors import ApiError

MAX_TITLE, MAX_PLACES, MAX_YEAR = 200, 10_000, 9000


def _title(value, now):
    title = " ".join(value.split()) if isinstance(value, str) else ""
    if not title or len(title) > MAX_TITLE:
        raise ApiError("invalid_input", f"A title is needed, up to {MAX_TITLE} letters.")
    return title


def _starts_at(value, now):
    try:
        moment = parse_time(value)
    except ValueError:
        raise ApiError("invalid_input",
                       "The start must be a time like 2027-05-01T08:00:00Z.") from None
    if not iso(now) < iso(moment) or moment.year > MAX_YEAR:
        raise ApiError("invalid_input", "The start must be in the future.")
    return iso(moment)


def _places(value, now):
    # type() rather than isinstance(): true must not pass as 1.
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise ApiError("invalid_input",
                       f"Places must be a whole number from 1 to {MAX_PLACES}.")
    return value


_FIELDS = {"title": _title, "starts_at": _starts_at, "places": _places}


def _contact_ids(conn, value):
    if not isinstance(value, list):
        raise ApiError("invalid_input", "'contacts' must be a list of organisers' ids.")
    organisers = {row["id"] for row in conn.execute(
        "SELECT id FROM members WHERE organiser = 1 AND active = 1")}
    if any(type(i) is not int or i not in organisers for i in value):
        raise ApiError("invalid_input", "Only current organisers can be contacts.")
    return list(dict.fromkeys(value))  # no repeats, order kept


def _row(conn, trip_id):
    row = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if row is None:
        raise ApiError("not_found", "There is no such trip.")
    return row


def _open_row(conn, trip_id, now):
    """A trip that may still be changed."""
    row = _row(conn, trip_id)
    if row["cancelled"]:
        raise ApiError("trip_cancelled", "That trip has been cancelled.")
    if trips.has_started(row, now):
        raise ApiError("trip_started", "That trip has already started.")
    return row


def create(request):
    app = request.app
    with app.db.transaction() as conn:
        now = app.clock.now()
        values = {name: check(request.body.get(name), now)
                  for name, check in _FIELDS.items()}
        trip_id = conn.execute(
            "INSERT INTO trips (title, starts_at, places, created_at) VALUES (?,?,?,?)",
            (values["title"], values["starts_at"], values["places"], iso(now))).lastrowid
        trips.set_contacts(conn, trip_id, [request.member.id])
        actionlog.record(conn, now, "trip_created", request.member.id, trip_id=trip_id)
    return 201, {"id": trip_id}


def change(request):
    app, body, trip_id = request.app, request.body, request.params["id"]
    with app.db.transaction() as conn:
        now = app.clock.now()
        old = _open_row(conn, trip_id, now)
        values = {name: check(body[name], now)
                  for name, check in _FIELDS.items() if name in body}
        values = {k: v for k, v in values.items() if v != old[k]}
        contacts = None
        if "contacts" in body:
            contacts = _contact_ids(conn, body["contacts"])
            if set(contacts) == set(trips.contact_ids(conn, trip_id)):
                contacts = None
        if not values and contacts is None:
            return {}
        if values:
            # Column names come from _FIELDS, never from the request.
            columns = ", ".join(f"{column} = ?" for column in values)
            conn.execute(f"UPDATE trips SET {columns} WHERE id = ?",
                         (*values.values(), trip_id))
        if contacts is not None:
            trips.set_contacts(conn, trip_id, contacts)
        actionlog.record(conn, now, "trip_changed", request.member.id, trip_id=trip_id)
        if "starts_at" in values:  # other changes send nothing
            reminders.withdraw(conn, trip_id)  # they name the old time
            trips.mail_everyone_on(app, conn, _row(conn, trip_id), "time_changed")
        # More places or a new start can move people up, or offer them a place.
        # (Fewer places never does, so offers are not sent again for that.)
        new = _row(conn, trip_id)
        if new["places"] > old["places"] or "starts_at" in values:
            booking.allocate(app, conn, new, now)
    return {}


def cancel(request):
    app, trip_id = request.app, request.params["id"]
    with app.db.transaction() as conn:
        now = app.clock.now()
        trip = _open_row(conn, trip_id, now)
        conn.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
        actionlog.record(conn, now, "trip_cancelled", request.member.id, trip_id=trip_id)
        reminders.withdraw(conn, trip_id)
        trips.mail_everyone_on(app, conn, trip, "cancelled")
    return {}


def list_trips(request):
    """Upcoming trips, soonest first; ?past=true includes those already started."""
    with_past = request.query.get("past", "").lower() == "true"
    with request.app.db.read() as conn:
        now = request.app.clock.now()
        rows = conn.execute("SELECT * FROM trips ORDER BY starts_at, id").fetchall()
        return {"trips": [trips.view(request.app, conn, row, request.member)
                          for row in rows
                          if with_past or not trips.has_started(row, now)]}


def show(request):
    with request.app.db.read() as conn:
        return trips.view(request.app, conn, _row(conn, request.params["id"]),
                          request.member, detail=True)
