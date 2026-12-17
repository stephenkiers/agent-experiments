"""Trips: setting them up, changing, cancelling, listing and reading."""
from .. import actionlog, booking, mail, reminders, trips
from ..clock import parse_iso, to_iso
from ..errors import Refusal
from ..web import MEMBER, ORGANISER

MAX_TITLE, MAX_PLACES = 200, 1_000_000


def _title(value):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > MAX_TITLE:
        raise Refusal("invalid_input", f"A title of up to {MAX_TITLE} characters is needed.")
    return value.strip()


def _starts_at(value, now):
    try:
        moment = parse_iso(value)
    except ValueError:
        raise Refusal("invalid_input", "starts_at must be a time such as 2027-05-01T08:00:00Z.")
    # The year limit keeps conversion to club time from overflowing.
    if to_iso(moment) <= to_iso(now) or moment.year >= 9999:
        raise Refusal("invalid_input", "The start time must be in the future.")
    return to_iso(moment)


def _places(value):
    # type() rather than isinstance(): true and false are not numbers here.
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise Refusal("invalid_input", "places must be a whole number of at least 1.")
    return value


def _contacts(db, value):
    """A set of ids, each of a current organiser. It may be empty."""
    if not isinstance(value, list) or not all(type(i) is int and 0 < i < 2 ** 63 for i in value):
        raise Refusal("invalid_input", "contacts must be a list of organisers' member ids.")
    for member_id in value:
        if not db.execute("SELECT 1 FROM members WHERE id = ? AND organiser = 1 AND active = 1",
                          (member_id,)).fetchone():
            raise Refusal("invalid_input", "Only current organisers can be contacts.")
    return set(value)


def _set_contacts(db, trip_id, member_ids):
    db.execute("DELETE FROM trip_contacts WHERE trip_id = ?", (trip_id,))
    db.executemany("INSERT INTO trip_contacts (trip_id, member_id) VALUES (?, ?)",
                   [(trip_id, member_id) for member_id in member_ids])


def _time_mail_label(trip_id):
    return f"trip-time:{trip_id}"


def _drop_contact(db, member_id, now):
    db.execute("DELETE FROM trip_contacts WHERE member_id = ?", (member_id,))


def register(app):

    def tell_booked(db, trip_id, kind, **mail_options):
        """Email everyone going or waiting about the trip as it is now."""
        trip = trips.find(db, trip_id)
        reply_to = trips.reply_to(db, app.config, trip_id)
        for booking in trips.bookings(db, trip_id):
            if booking["active"]:
                values = {"name": booking["name"], "title": trip["title"],
                          "starts_at": parse_iso(trip["starts_at"])}
                app.mailer.queue(db, kind, booking["email"], values, reply_to=reply_to, **mail_options)

    def create(request):
        body, db = request.body, request.db
        title = _title(body.get("title"))
        starts_at = _starts_at(body.get("starts_at"), request.now)
        places = _places(body.get("places"))
        contacts = _contacts(db, body["contacts"]) if "contacts" in body else {request.member["id"]}
        trip_id = db.execute("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                             (title, starts_at, places)).lastrowid
        _set_contacts(db, trip_id, contacts)
        actionlog.record(db, request.now, request.member["id"], "trip_created", trip_id=trip_id)
        return 201, {"id": trip_id}

    def edit(request):
        body, db = request.body, request.db
        trip = trips.open_trip(db, request.params["id"], request.now)
        new = {column: trip[column] for column in ("title", "starts_at", "places")}
        if "title" in body:
            new["title"] = _title(body["title"])
        if "starts_at" in body:
            new["starts_at"] = _starts_at(body["starts_at"], request.now)
        if "places" in body:
            new["places"] = _places(body["places"])
        old_contacts = {row["id"] for row in trips.contacts(db, trip["id"])}
        contacts = _contacts(db, body["contacts"]) if "contacts" in body else old_contacts
        if contacts == old_contacts and all(new[column] == trip[column] for column in new):
            return {}

        db.execute("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
                   (new["title"], new["starts_at"], new["places"], trip["id"]))
        _set_contacts(db, trip["id"], contacts)
        if new["starts_at"] != trip["starts_at"]:
            mail.withdraw(db, _time_mail_label(trip["id"]))  # an unsent older time is now wrong
            mail.withdraw(db, booking.offer_label(trip["id"]))
            tell_booked(db, trip["id"], "time_changed", about=_time_mail_label(trip["id"]),
                        expires_at=parse_iso(new["starts_at"]))
            reminders.start_time_changed(db, app.config, trip["id"])
        # More places, or a trip put back out of the late window, may let people in.
        # A new time also withdrew any offers, so those still open are made again.
        changed = trips.find(db, trip["id"])
        if (new["places"] > trip["places"] or new["starts_at"] != trip["starts_at"]
                or not trips.in_late_window(changed, request.now, app.config)):
            app.bookings.allocate(db, trip["id"], request.now)
        actionlog.record(db, request.now, request.member["id"], "trip_changed", trip_id=trip["id"])
        return {}

    def cancel(request):
        db = request.db
        trip = trips.open_trip(db, request.params["id"], request.now)
        db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip["id"],))
        mail.withdraw(db, _time_mail_label(trip["id"]))
        mail.withdraw(db, booking.offer_label(trip["id"]))
        reminders.withdraw_trip(db, trip["id"])
        tell_booked(db, trip["id"], "cancelled")
        actionlog.record(db, request.now, request.member["id"], "trip_cancelled", trip_id=trip["id"])
        return {}

    def list_trips(request):
        past = request.query.get("past", "false").lower()
        if past not in ("true", "false"):
            raise Refusal("invalid_input", "past must be true or false.")
        after = "" if past == "true" else to_iso(request.now)
        rows = request.db.execute("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id",
                                  (after,)).fetchall()
        return {"trips": [trips.view(request.db, trip, request.member, request.now, app.config)
                          for trip in rows]}

    def read(request):
        trip = trips.find(request.db, request.params["id"])
        return trips.view(request.db, trip, request.member, request.now, app.config, detail=True)

    router = app.router
    router.add("POST", "/trips", create, ORGANISER)
    router.add("GET", "/trips", list_trips, MEMBER)
    router.add("GET", "/trips/{id}", read, MEMBER)
    router.add("PATCH", "/trips/{id}", edit, ORGANISER)
    router.add("POST", "/trips/{id}/cancel", cancel, ORGANISER)
    app.on_switched_off.append(_drop_contact)
    app.on_demoted.append(_drop_contact)
