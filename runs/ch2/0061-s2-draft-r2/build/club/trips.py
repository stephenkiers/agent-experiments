"""Trips: reading one, setting one up, changing and cancelling."""
from . import bookings, clock, fields, mail, members
from .errors import Refused


class Trip:
    """A trip and its bookings as they stand now. Reload after changing them."""

    def __init__(self, ctx, trip_id):
        row = None
        if 0 < trip_id < 2**62:
            row = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
        if row is None:
            raise Refused(404, "There is no such trip.")
        self.id = row["id"]
        self.title = row["title"]
        self.starts_at = clock.parse(row["starts_at"])
        self.places = row["places"]
        self.cancelled = bool(row["cancelled"])
        self.empty_alert_sent = bool(row["empty_alert_sent"])
        self.bookings = ctx.all("SELECT * FROM bookings WHERE trip_id = ? ORDER BY id", self.id)

    @property
    def going(self):
        return [b for b in self.bookings if b["status"] == "going"]

    @property
    def waiting(self):
        return [b for b in self.bookings if b["status"] == "waiting"]

    @property
    def taken(self):
        return sum(bookings.size(b) for b in self.going)

    @property
    def free(self):
        """Never negative, even if places were cut below the number going."""
        return max(self.places - self.taken, 0)

    def booking(self, member_id):
        return next((b for b in self.bookings if b["member_id"] == member_id), None)

    def position(self, booking):
        return [b["id"] for b in self.waiting].index(booking["id"]) + 1

    def started(self, ctx):
        return ctx.now >= self.starts_at

    def check_open(self, ctx):
        if self.cancelled:
            raise Refused(409, "This trip has been cancelled.")
        if self.started(ctx):
            raise Refused(409, "This trip has already started.")


def _short_name(name):
    """'Mary O'Brien' becomes 'Mary O.', so members don't see full names."""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def view(ctx, trip, viewer, detail=False):
    """A trip as `viewer` is allowed to see it. `detail` adds the people."""
    mine = trip.booking(viewer["id"])
    me = {"status": "none"}
    if mine:
        me = {"status": mine["status"]}
        if mine["status"] == "waiting":
            if bookings.can_accept(ctx, trip, mine):
                me = {"status": "offered"}
            else:
                me["position"] = trip.position(mine)
        if mine["guest_name"]:
            me["guest_name"] = mine["guest_name"]
    result = {"id": trip.id, "title": trip.title, "starts_at": clock.show(trip.starts_at),
              "places": trip.places, "places_taken": trip.taken,
              "cancelled": trip.cancelled, "me": me}
    if not detail:
        return result

    def person(booking):
        return members.get(ctx, booking["member_id"], include_removed=True)

    if viewer["organiser"]:
        def entry(booking):
            member = person(booking)
            row = {"member_id": member["id"], "name": member["name"], "phone": member["phone"]}
            if booking["guest_name"]:
                row["guest_name"] = booking["guest_name"]
            return row

        result["going"] = [entry(b) for b in trip.going]
        result["waiting"] = [entry(b) for b in trip.waiting]
        result["contacts"] = [r["member_id"] for r in ctx.all(
            "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip.id)]
    elif mine and mine["status"] == "going":
        names = []
        for booking in trip.going:
            if booking["member_id"] != viewer["id"]:
                names.append(person(booking)["name"])
            if booking["guest_name"]:
                names.append(booking["guest_name"])
        result["going"] = [{"name": _short_name(name)} for name in names]
    return result


def listing(ctx, viewer, include_past):
    """Soonest first. Past trips only when asked for."""
    rows = ctx.all("SELECT id FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                   include_past, clock.show(ctx.now))
    return [view(ctx, Trip(ctx, row["id"]), viewer) for row in rows]


def _start_time(ctx, value):
    try:
        moment = clock.parse(value)
    except ValueError:
        raise Refused(400, "starts_at must be a time like 2027-05-01T08:00:00Z.") from None
    if moment <= ctx.now:
        raise Refused(400, "The start time must be in the future.")
    return moment


def create(ctx, organiser, body):
    title = fields.text(body.get("title"), "title")
    starts_at = _start_time(ctx, body.get("starts_at"))
    places = fields.whole_number(body.get("places"), "places")
    trip_id = ctx.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                      title, clock.show(starts_at), places).lastrowid
    ctx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, organiser["id"])
    bookings.settle(ctx, trip_id)
    return trip_id


def _contact_ids(ctx, value):
    if not isinstance(value, list):
        raise Refused(400, "contacts must be a list of organisers' member ids.")
    for member_id in value:
        if not members.get(ctx, member_id)["organiser"]:
            raise Refused(400, "Only organisers can be a trip's contacts.")
    return sorted(set(value))


def change(ctx, trip_id, body):
    old = Trip(ctx, trip_id)
    old.check_open(ctx)
    # Check everything before changing anything.
    title = fields.text(body["title"], "title") if "title" in body else old.title
    starts_at = (_start_time(ctx, body["starts_at"])
                 if "starts_at" in body else old.starts_at)
    places = (fields.whole_number(body["places"], "places")
              if "places" in body else old.places)
    contacts = _contact_ids(ctx, body["contacts"]) if "contacts" in body else None

    ctx.run("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
            title, clock.show(starts_at), places, trip_id)
    if contacts is not None:
        ctx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
        for member_id in contacts:
            ctx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)

    if (title, starts_at) != (old.title, old.starts_at):
        trip = Trip(ctx, trip_id)
        for booking in trip.bookings:
            member = members.get(ctx, booking["member_id"])
            mail.changed(ctx, member, trip, old.title, old.starts_at)
    bookings.settle(ctx, trip_id)


def cancel(ctx, trip_id):
    trip = Trip(ctx, trip_id)
    trip.check_open(ctx)
    ctx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for booking in trip.bookings:
        mail.cancelled(ctx, members.get(ctx, booking["member_id"]), trip)
