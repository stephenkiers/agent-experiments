"""The booking engine: signing up, dropping out, accepting and the waiting list.

The rules:

* First come, first served. Outside the late window a free place goes at once to
  the first person waiting who fits; someone with a guest needs two, and is passed
  over (keeping their spot) while there is only one.
* In the late window (`late_window_hours` before the start) nothing is handed out:
  everyone waiting who fits is offered the place and the first to accept gets it.
  Offers are not stored; see trips.is_offered().
* A newcomer gets a free place only if nobody waiting could use it.
* The service never takes a place away, so a trip can be over-full.

Each call checks and changes inside one transaction, and transactions run one at
a time, so two people can never both get the last place. Whatever frees places
must then call allocate().
"""

from . import actionlog, reminders, trips
from .clock import parse_time
from .errors import ApiError
from .members import MAX_NAME, club_contact


# --- shared steps -----------------------------------------------------------

def _trip(conn, trip_id):
    row = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if row is None:
        raise ApiError("not_found", "There is no such trip.")
    return row


def _open_trip(conn, trip_id, now):
    """A trip whose bookings may still be changed."""
    trip = _trip(conn, trip_id)
    if trip["cancelled"]:
        raise ApiError("trip_cancelled", "That trip has been cancelled.")
    if trips.has_started(trip, now):
        raise ApiError("trip_started", "That trip has already started.")
    return trip


def _target(request, conn, active_only=False):
    """The id of the member the call is about: the caller, or for organisers
    whoever `member_id` names."""
    member_id = request.body.get("member_id")
    if member_id is None:
        member_id = request.member.id
    if type(member_id) is not int or not 0 < member_id < 2**63:
        raise ApiError("invalid_input", "'member_id' must be a member's id.")
    if member_id != request.member.id and not request.member.organiser:
        raise ApiError("not_allowed", "Only an organiser can do that for someone else.")
    row = conn.execute("SELECT active FROM members WHERE id = ?",
                       (member_id,)).fetchone()
    # An active member is also required of the caller: they may have been switched
    # off since the request was let in.
    if row is None or (active_only and not row["active"]):
        raise ApiError("not_found", "There is no such member.")
    return member_id


def _guest_name(value):
    if value is None:
        return None
    if not isinstance(value, str) or len(value.strip()) > MAX_NAME:
        raise ApiError("invalid_input",
                       f"'guest_name' must be a name, up to {MAX_NAME} letters.")
    return " ".join(value.split()) or None


def _find(conn, trip_id, member_id):
    """(every booking on the trip, this member's or None)."""
    on_it = trips.bookings(conn, trip_id)
    return on_it, next((b for b in on_it if b["member_id"] == member_id), None)


def _position(on_it, mine):
    queue = [b["member_id"] for b in on_it if b["status"] == "waiting"]
    return queue.index(mine["member_id"]) + 1


def _status(conn, trip_id, member_id):
    """The reply to every booking call: where this member now stands."""
    on_it, mine = _find(conn, trip_id, member_id)
    if mine is None:
        return {"status": "none"}
    if mine["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": _position(on_it, mine)}


# --- mail -------------------------------------------------------------------

def _mail(app, conn, trip, booking, kind, expires_at=None, member_id=None, **values):
    app.mailer.queue(
        conn, booking["email"], kind,
        {**trips.mail_values(app.config, trip), "name": booking["name"],
         "guest_name": booking["guest_name"], **values},
        reply_to=trips.reply_to(conn, app.config, trip["id"]), expires_at=expires_at,
        trip_id=trip["id"], member_id=member_id)


def _confirm(app, conn, trip, member_id):
    """Tell someone they have a place, or where they are in the queue."""
    on_it, mine = _find(conn, trip["id"], member_id)
    if mine["status"] == "going":
        _mail(app, conn, trip, mine, "signup")
    else:
        _mail(app, conn, trip, mine, "waiting", position=str(_position(on_it, mine)))


def _guest_mail(app, conn, trip, member_id):
    on_it, mine = _find(conn, trip["id"], member_id)
    status = ("going" if mine["status"] == "going"
              else f"on the waiting list, number {_position(on_it, mine)}")
    _mail(app, conn, trip, mine, "guest", status=status,
          guest_name=mine["guest_name"] or "none")


def _tell_contacts(app, conn, trip, now, booking, what):
    """In the late window, let the trip's contacts know so they can phone people."""
    if not trips.is_late(trip, now, app.config):
        return
    who = booking["name"]
    if booking["guest_name"]:
        who += f" (guest: {booking['guest_name']})"
    ids = trips.contact_ids(conn, trip["id"])
    people = [conn.execute("SELECT name, email FROM members WHERE id = ?",
                           (i,)).fetchone() for i in ids]
    if not people:
        people = [{"name": "organiser", "email": club_contact(conn, app.config)}]
    replies = trips.reply_to(conn, app.config, trip["id"])
    for person in people:
        app.mailer.queue(
            conn, person["email"], "contact_notice",
            {**trips.mail_values(app.config, trip), "name": person["name"],
             "member_name": who, "status": what}, reply_to=replies)


# --- allocation -------------------------------------------------------------

def allocate(app, conn, trip, now, only=None):
    """Pass free places to the waiting list: hand them out, or in the late window
    offer them. Call after anything that frees places, in the same transaction.

    trip: the trip's row as it now is. only: in the late window, email the offer
    to just this member id.
    """
    if trip["cancelled"] or trips.has_started(trip, now):
        return
    on_it = trips.bookings(conn, trip["id"])
    free = trips.free_places(trip, on_it)
    waiting = [b for b in on_it if b["status"] == "waiting"]
    if trips.is_late(trip, now, app.config):
        start = parse_time(trip["starts_at"])
        for booking in waiting:
            if trips.seats(booking) <= free and only in (None, booking["member_id"]):
                _mail(app, conn, trip, booking, "offer", expires_at=start,
                      member_id=booking["member_id"])
        return
    for booking in waiting:
        if trips.seats(booking) <= free:
            free -= trips.seats(booking)
            _take_place(conn, trip["id"], booking["member_id"])
            _mail(app, conn, trip, booking, "promoted")


def _take_place(conn, trip_id, member_id):
    conn.execute("UPDATE bookings SET status = 'going'"
                 " WHERE trip_id = ? AND member_id = ?", (trip_id, member_id))


def _delete(conn, trip_id, member_id):
    reminders.withdraw(conn, trip_id, member_id)
    conn.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?",
                 (trip_id, member_id))


def release_member(app, conn, member_id):
    """Switch-off hook: free their places on trips still to come. They are not
    emailed, and past and cancelled trips keep them as history."""
    now = app.clock.now()
    rows = conn.execute(
        "SELECT t.*, b.status AS booked FROM bookings b JOIN trips t"
        " ON t.id = b.trip_id WHERE b.member_id = ? ORDER BY t.starts_at, t.id",
        (member_id,)).fetchall()
    for trip in rows:
        if trip["cancelled"] or trips.has_started(trip, now):
            continue
        _delete(conn, trip["id"], member_id)
        if trip["booked"] == "going":
            allocate(app, conn, trip, now)


# --- endpoints --------------------------------------------------------------

def sign_up(request):
    """Join a trip, or add a guest to a booking. Repeating it changes nothing."""
    app, trip_id = request.app, request.params["id"]
    guest = _guest_name(request.body.get("guest_name"))
    with app.db.transaction() as conn:
        now = app.clock.now()
        trip = _open_trip(conn, trip_id, now)
        member_id = _target(request, conn, active_only=True)
        on_it, mine = _find(conn, trip_id, member_id)
        if mine is None:
            _join(request, conn, trip, on_it, member_id, guest, now)
        elif guest:
            _add_guest(request, conn, trip, on_it, mine, guest, now)
        return _status(conn, trip_id, member_id)


def _check_guest_allowed(config):
    if config.guest_limit < 1:
        raise ApiError("guest_limit", "Guests can't be brought on club trips.")


def _could_use(on_it, free):
    """Whether someone already waiting fits in the free places."""
    return any(b["status"] == "waiting" and trips.seats(b) <= free for b in on_it)


def _join(request, conn, trip, on_it, member_id, guest, now):
    app = request.app
    if guest:
        _check_guest_allowed(app.config)
    free = trips.free_places(trip, on_it)
    fits = (2 if guest else 1) <= free and not _could_use(on_it, free)
    conn.execute(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name)"
        " VALUES (?,?,?,?)",
        (trip["id"], member_id, "going" if fits else "waiting", guest))
    actionlog.record(conn, now, "signup", request.member.id, member_id, trip["id"])
    _confirm(app, conn, trip, member_id)
    if not fits:  # joining in the late window may come with an offer straight away
        allocate(app, conn, trip, now, only=member_id)


def _add_guest(request, conn, trip, on_it, mine, guest, now):
    app, member_id = request.app, mine["member_id"]
    if mine["guest_name"]:
        if mine["guest_name"].casefold() == guest.casefold():
            return  # a repeat
        raise ApiError("guest_limit", "Only one guest per trip. To bring someone "
                                      "else, remove the current guest first.")
    _check_guest_allowed(app.config)
    if mine["status"] == "going":
        # A place that someone waiting could use is theirs, not the guest's.
        free = trips.free_places(trip, on_it)
        if free < 1 or _could_use(on_it, free):
            raise ApiError("trip_full", "There is no free place for a guest. "
                                        "Your booking has not changed.")
    conn.execute("UPDATE bookings SET guest_name = ?"
                 " WHERE trip_id = ? AND member_id = ?", (guest, trip["id"], member_id))
    actionlog.record(conn, now, "guest_added", request.member.id, member_id, trip["id"])
    _guest_mail(app, conn, trip, member_id)


def drop_out(request):
    app, trip_id = request.app, request.params["id"]
    with app.db.transaction() as conn:
        now = app.clock.now()
        trip = _open_trip(conn, trip_id, now)
        member_id = _target(request, conn)
        _, mine = _find(conn, trip_id, member_id)
        if mine is not None:  # not on it: succeed and say so
            _delete(conn, trip_id, member_id)
            actionlog.record(conn, now, "dropout", request.member.id, member_id,
                             trip_id)
            _mail(app, conn, trip, mine, "dropout")
            if mine["status"] == "going":
                _tell_contacts(app, conn, trip, now, mine, "has dropped out")
                allocate(app, conn, trip, now)
        return _status(conn, trip_id, member_id)


def accept(request):
    """Take a place offered in the late window."""
    app, trip_id = request.app, request.params["id"]
    with app.db.transaction() as conn:
        now = app.clock.now()
        trip = _open_trip(conn, trip_id, now)
        member_id = _target(request, conn, active_only=True)
        on_it, mine = _find(conn, trip_id, member_id)
        if mine is None:
            raise ApiError("place_gone", "There is no place on offer to you, as you "
                                         "are not on the waiting list.")
        if mine["status"] == "waiting":
            if not trips.is_offered(trip, mine, on_it, now, app.config):
                raise ApiError("place_gone", "Sorry, that place has gone. You are "
                                             "still on the waiting list.")
            _take_place(conn, trip_id, member_id)
            actionlog.record(conn, now, "accept", request.member.id, member_id,
                             trip_id)
            _confirm(app, conn, trip, member_id)
            _tell_contacts(app, conn, trip, now, mine, "has taken a free place")
        return _status(conn, trip_id, member_id)


def remove_guest(request):
    """The member keeps their place or their spot in the queue."""
    app, trip_id = request.app, request.params["id"]
    with app.db.transaction() as conn:
        now = app.clock.now()
        trip = _open_trip(conn, trip_id, now)
        member_id = _target(request, conn)
        _, mine = _find(conn, trip_id, member_id)
        if mine is not None and mine["guest_name"]:
            conn.execute("UPDATE bookings SET guest_name = NULL"
                         " WHERE trip_id = ? AND member_id = ?", (trip_id, member_id))
            actionlog.record(conn, now, "guest_removed", request.member.id, member_id,
                             trip_id)
            _guest_mail(app, conn, trip, member_id)
            if mine["status"] == "going":
                _tell_contacts(app, conn, trip, now, mine, "no longer brings a guest")
                allocate(app, conn, trip, now)
            else:  # needing only one place, they may now fit
                allocate(app, conn, trip, now,
                         only=member_id if trips.is_late(trip, now, app.config) else None)
        return _status(conn, trip_id, member_id)
