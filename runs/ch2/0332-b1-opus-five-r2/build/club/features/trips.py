"""Trips: setting them up, changing, cancelling, listing and reading.

Organisers only:

* ``POST /trips`` ``{"title", "starts_at", "places"}`` -> 201 ``{"id"}``.
  The start must be in the future and places a whole number of at least 1
  (plan item 38). The creator is the trip's first contact.
* ``PATCH /trips/{id}`` any of ``title``, ``starts_at``, ``places``,
  ``contacts`` -> ``{}``. ``contacts`` is a list of current organisers'
  member ids and may be empty (replies then go to the club contact).
  Lowering places below the places taken leaves the trip over-full; nobody
  loses their place (client answer Q5).
* ``POST /trips/{id}/cancel`` -> ``{}``.

Edits and cancels are refused once a trip has started (409 ``trip_started``,
plan item 14) or been cancelled (409 ``trip_cancelled``, plan item 13).

Mail (plan items 10 and 12, client answer Q15), all with ``reply_to`` set to
the trip's contacts:

* a new start time is emailed (``time_changed``) to everyone going or waiting;
* a cancellation is emailed (``cancelled``) to everyone going or waiting;
* a new title, new places or new contacts send nothing from here (more places
  or a new time may move people up, which the booking rules in
  club/features/bookings.py do, and mail about, through the events emitted).

Every creation, change and cancellation is written to the organiser log.

Anyone logged in:

* ``GET /trips`` -> ``{"trips": [...]}``: trips not yet started, soonest
  first, cancelled ones included. ``?past=true`` adds trips that have started.
* ``GET /trips/{id}`` -> the trip, with the lists the caller may see (see
  club/trips.py ``describe``).

A switched-off or demoted organiser is taken off every trip's contacts.
"""

from .. import actionlog, events, members, trips
from ..clock import to_iso
from ..errors import conflict, invalid_input, not_found
from ..store import next_id
from ..validate import field_int, field_str, field_time, query_bool

TITLE_MAX = 200
EDITABLE = ("title", "starts_at", "places", "contacts")


def read_title(body, required):
    return field_str(body, "title", required=required, max_length=TITLE_MAX)


def read_places(body, required):
    return field_int(body, "places", required=required, minimum=1)


def read_start(body, required, now):
    moment = field_time(body, "starts_at", required=required)
    if moment is not None and moment <= now:
        raise invalid_input("'starts_at' must be in the future.")
    return moment


def read_contacts(state, body):
    """The ``contacts`` list as member ids of current organisers, or None if not sent."""
    if body.get("contacts") is None:
        return None
    value = body["contacts"]
    if not isinstance(value, list):
        raise invalid_input("'contacts' must be a list of organisers' member ids, like [1, 4].")
    chosen = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            raise invalid_input("'contacts' must be a list of organisers' member ids, like [1, 4].")
        member = members.get_member(state, item)
        if member is None or not member["active"] or not member["organiser"]:
            raise invalid_input(f"Member {item} is not a current organiser, so cannot be a trip contact.")
        if item not in chosen:
            chosen.append(item)
    return chosen


def find_trip(state, trip_id):
    trip = trips.get_trip(state, trip_id)
    if trip is None:
        raise not_found("There is no trip with that id.")
    return trip


def refuse_unless_open(trip, now, doing):
    if trip["cancelled"]:
        raise conflict("trip_cancelled", f"This trip has been cancelled, so you cannot {doing} it.")
    if trips.has_started(trip, now):
        raise conflict("trip_started", f"This trip has already started, so you cannot {doing} it.")


def setup(app):
    router = app.router

    def mail_everyone_booked(state, trip, kind, now):
        """Email ``kind`` to each current member going or waiting."""
        reply_to = trips.reply_to(state, trip, app.club_contact(state))
        for member_id in trips.everyone_booked(trip):
            member = members.get_member(state, member_id)
            if member is None or not member["active"] or not member["email"]:
                continue
            app.mailer.queue(
                state, kind, to=member["email"], now=now, reply_to=reply_to,
                values={"name": member["name"], "title": trip["title"], "starts_at": trips.starts_at(trip)},
            )

    def drop_contact(state, member, now):
        trips.remove_contact(state, member["id"])

    app.events.on(events.MEMBER_SWITCHED_OFF, drop_contact)
    app.events.on(events.ORGANISER_DEMOTED, drop_contact)

    @router.route("POST", "/trips")
    def create_trip(ctx):
        now = ctx.now()
        with app.store.transaction() as state:
            caller = ctx.organiser(state)
            body = ctx.body
            title = read_title(body, required=True)
            start = read_start(body, required=True, now=now)
            places = read_places(body, required=True)
            trip_id = next_id(state, "trip")
            state["trips"][str(trip_id)] = {
                "id": trip_id,
                "title": title,
                "starts_at": to_iso(start),
                "places": places,
                "cancelled": False,
                "contacts": [caller["id"]],
                "created_by": caller["id"],
                "created_at": to_iso(now),
                "going": [],
                "waiting": [],
            }
            actionlog.record(state, now, actionlog.TRIP_CREATED, by=caller, trip_id=trip_id)
        return 201, {"id": trip_id}

    @router.route("PATCH", "/trips/{id}")
    def change_trip(ctx, id):
        now = ctx.now()
        with app.store.transaction() as state:
            caller = ctx.organiser(state)
            trip = find_trip(state, id)
            refuse_unless_open(trip, now, "change")
            body = ctx.body
            title = read_title(body, required=False)
            start = read_start(body, required=False, now=now)
            places = read_places(body, required=False)
            contacts = read_contacts(state, body)
            if all(v is None for v in (title, start, places, contacts)):
                raise invalid_input("Send at least one of 'title', 'starts_at', 'places' or 'contacts'.")

            changed = False
            if title is not None and title != trip["title"]:
                trip["title"] = title
                changed = True
            if contacts is not None and contacts != trip["contacts"]:
                trip["contacts"] = contacts
                changed = True
            time_changed = start is not None and start != trips.starts_at(trip)
            if time_changed:
                trip["starts_at"] = to_iso(start)
                changed = True
            places_changed = places is not None and places != trip["places"]
            if places_changed:
                trip["places"] = places
                changed = True

            if not changed:
                return {}
            actionlog.record(state, now, actionlog.TRIP_CHANGED, by=caller, trip_id=trip["id"])
            if time_changed:
                mail_everyone_booked(state, trip, "time_changed", now)
                app.events.emit(events.TRIP_TIME_CHANGED, state, trip, now)
            if places_changed:
                app.events.emit(events.TRIP_PLACES_CHANGED, state, trip, now)
        return {}

    @router.route("POST", "/trips/{id}/cancel")
    def cancel_trip(ctx, id):
        now = ctx.now()
        with app.store.transaction() as state:
            caller = ctx.organiser(state)
            trip = find_trip(state, id)
            refuse_unless_open(trip, now, "cancel")
            trip["cancelled"] = True
            actionlog.record(state, now, actionlog.TRIP_CANCELLED, by=caller, trip_id=trip["id"])
            mail_everyone_booked(state, trip, "cancelled", now)
            app.events.emit(events.TRIP_CANCELLED, state, trip, now)
        return {}

    @router.route("GET", "/trips")
    def list_trips(ctx):
        include_past = query_bool(ctx.query, "past")
        now = ctx.now()
        with app.store.read() as state:
            caller = ctx.member(state)
            found = [t for t in trips.all_trips(state) if include_past or not trips.has_started(t, now)]
            found.sort(key=lambda t: (trips.starts_at(t), t["id"]))
            return {"trips": [trips.describe(state, t, caller, now, app.late_window) for t in found]}

    @router.route("GET", "/trips/{id}")
    def read_trip(ctx, id):
        now = ctx.now()
        with app.store.read() as state:
            caller = ctx.member(state)
            return trips.describe(state, find_trip(state, id), caller, now, app.late_window, full=True)

