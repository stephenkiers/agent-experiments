"""Trips: organisers set them up; everyone logged in can list and read them.

    POST /trips              organiser  {"title", "starts_at", "places"}         201 {"id"}
    PATCH /trips/{id}        organiser  any of title, starts_at, places, contacts  {}
    POST /trips/{id}/cancel  organiser                                         {}
    GET  /trips              anyone     {"trips": [...]}  upcoming, soonest first;
                                        ?past=true adds trips that have started
    GET  /trips/{id}         anyone     the trip

Rules (see trips.py for the record and how it is shown):

* A new or moved start time must be in the future; places is a whole number
  of at least 1.  ``contacts`` is a list of organisers' member ids.
* A started or cancelled trip cannot be edited or cancelled.  A cancelled trip
  stays listed with ``cancelled: true``.
* Lowering places below the number going leaves the trip over-full; nobody
  loses their place.
* Cancelling emails everyone going or waiting (``cancelled``).  Moving the
  start time emails them the new time (``time_changed``).  A new title or
  new contacts send nothing.
* Every create, change and cancel is written to the action log.
"""

from . import actionlog, trips, validate
from .auth import MEMBER, ORGANISER
from .clock import format_utc

TITLE_LENGTH = 200
MOST_PLACES = 10_000


def _title(body, required):
    return validate.text(body, "title", required=required, max_length=TITLE_LENGTH)


def _places(body, required):
    return validate.whole_number(body, "places", required=required, minimum=1,
                                 maximum=MOST_PLACES)


def _mail_everyone(app, state, trip, kind):
    """Email everyone going or waiting about ``trip``; pointless once it has started."""
    reply_to = trips.reply_to(state, trip)
    for member, status, position in trips.booked_people(state, trip):
        values = trips.mail_values(app, trip, member,
                                   status=trips.status_sentence(status, position),
                                   position=position)
        app.mailer.queue(state, kind, member["email"], values, reply_to=reply_to,
                         expires_at=trips.starts_at(trip))


def setup(app):
    app.member_hooks.switched_off.append(trips.drop_contact)
    app.member_hooks.demoted.append(trips.drop_contact)


def register(router):
    @router.route("POST", "/trips", auth=ORGANISER)
    def create_trip(app, req):
        body = req.body
        validate.only(body, {"title", "starts_at", "places"})
        title = _title(body, required=True)
        start = validate.utc_time(body, "starts_at")
        places = _places(body, required=True)
        with app.store.transaction() as state:
            now = app.clock.now()
            trips.check_in_future(start, now)
            trip = trips.add(state, title, start, places, req.member["id"], now)
            actionlog.record(state, now, actionlog.TRIP_CREATED,
                             by=req.member["id"], trip=trip["id"])
            return 201, {"id": trip["id"]}

    @router.route("PATCH", "/trips/{id}", auth=ORGANISER)
    def change_trip(app, req):
        body = req.body
        validate.only(body, {"title", "starts_at", "places", "contacts"})
        title = _title(body, required=False)
        start = validate.utc_time(body, "starts_at", required=False)
        places = _places(body, required=False)
        contacts = validate.id_list(body, "contacts", required=False)
        with app.store.transaction() as state:
            now = app.clock.now()
            trip = trips.find(state, req.params["id"])
            trips.check_changeable(trip, now)
            if contacts is not None:
                trips.check_contacts(state, contacts)

            time_changed = start is not None and start != trips.starts_at(trip)
            if time_changed:
                trips.check_in_future(start, now)
            places_changed = places is not None and places != trip["places"]
            changed = time_changed or places_changed
            if title is not None and title != trip["title"]:
                trip["title"] = title
                changed = True
            if contacts is not None and contacts != trip["contacts"]:
                trip["contacts"] = contacts
                changed = True
            if places_changed:
                trip["places"] = places
            if time_changed:
                trip["starts_at"] = format_utc(start)

            if not changed:
                return {}
            actionlog.record(state, now, actionlog.TRIP_CHANGED,
                             by=req.member["id"], trip=trip["id"])
            if time_changed:
                _mail_everyone(app, state, trip, "time_changed")
                app.trip_hooks.run("time_changed", state, trip, now)
            if places_changed:
                app.trip_hooks.run("places_changed", state, trip, now)
        return {}

    @router.route("POST", "/trips/{id}/cancel", auth=ORGANISER)
    def cancel_trip(app, req):
        with app.store.transaction() as state:
            now = app.clock.now()
            trip = trips.find(state, req.params["id"])
            trips.check_changeable(trip, now)
            trip["cancelled"] = True
            actionlog.record(state, now, actionlog.TRIP_CANCELLED,
                             by=req.member["id"], trip=trip["id"])
            _mail_everyone(app, state, trip, "cancelled")
            app.trip_hooks.run("cancelled", state, trip, now)
        return {}

    @router.route("GET", "/trips", auth=MEMBER)
    def list_trips(app, req):
        include_past = validate.query_flag(req.query, "past")
        with app.store.read() as state:
            now = app.clock.now()
            chosen = [t for t in state["trips"].values()
                      if include_past or not trips.has_started(t, now)]
            chosen.sort(key=lambda t: (trips.starts_at(t), t["id"]))
            hours = app.config.late_window_hours
            return {"trips": [trips.summary(state, t, req.member, now, hours) for t in chosen]}

    @router.route("GET", "/trips/{id}", auth=MEMBER)
    def show_trip(app, req):
        with app.store.read() as state:
            trip = trips.find(state, req.params["id"])
            return trips.detail(state, trip, req.member, app.clock.now(),
                                app.config.late_window_hours)
