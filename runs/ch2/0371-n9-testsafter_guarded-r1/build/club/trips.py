"""Organisers' work on trips, and how a trip is shown to each kind of viewer."""
from . import booking
from .common import Refused, format_time, parse_time


def _title(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        raise Refused(400, "Please give the trip a title of up to 200 characters.")
    return " ".join(value.split())


def _starts_at(work, value):
    try:
        moment = parse_time(value)
    except (AttributeError, ValueError, OverflowError):
        raise Refused(400, "Please give the start time like 2027-05-01T08:00:00Z.")
    if moment <= work.now:
        raise Refused(400, "A trip must start in the future.")
    return format_time(moment)


def _places(value):
    if type(value) is not int or not 1 <= value <= 100000:
        raise Refused(400, "A trip needs a whole number of places, at least 1.")
    return value


def _reserve_limit(value):
    if value is not None and (type(value) is not int or not 0 <= value <= 100000):
        raise Refused(400, "The waiting list limit must be a whole number from 0 to 100000, "
                           "or null for no limit.")
    return value


def _description(value):
    if not isinstance(value, str) or len(value) > 5000:
        raise Refused(400, "The description must be text of up to 5000 characters.")
    return value.strip()


def _meeting_point(value):
    text = " ".join(value.split()) if isinstance(value, str) else None
    if text is None or len(text) > 200:
        raise Refused(400, "The meeting point must be text of up to 200 characters.")
    return text


def _contacts(work, value):
    if not isinstance(value, list) or any(type(i) is not int or not 0 < i < 2**62 for i in value):
        raise Refused(400, "Contacts must be a list of organisers' member numbers.")
    for member_id in value:
        if not work.conn.execute("SELECT 1 FROM members WHERE id = ? AND active AND organiser",
                                 (member_id,)).fetchone():
            raise Refused(400, "Only current organisers can be contacts for a trip.")
    return sorted(set(value))


def create(work, body):
    fields = (_title(body.get("title")), _starts_at(work, body.get("starts_at")),
              _places(body.get("places")), _description(body.get("description", "")),
              _meeting_point(body.get("meeting_point", "")),
              _reserve_limit(body.get("reserve_limit")))
    trip_id = work.conn.execute(
        "INSERT INTO trips (title, starts_at, places, description, meeting_point, reserve_limit) "
        "VALUES (?,?,?,?,?,?)",
        fields).lastrowid
    work.conn.execute("INSERT INTO contacts VALUES (?, ?)", (trip_id, work.actor["id"]))
    work.record("trip_create", None, trip_id)
    return trip_id


def copy(work, trip_id, body):
    """A new, empty trip like an old one, which may be past or cancelled."""
    trip = booking.get_trip(work, trip_id)
    starts_at = _starts_at(work, body.get("starts_at"))
    new_id = work.conn.execute(
        "INSERT INTO trips (title, starts_at, places, description, meeting_point, reserve_limit) "
        "SELECT title, ?, places, description, meeting_point, reserve_limit "
        "FROM trips WHERE id = ?",
        (starts_at, trip["id"])).lastrowid
    work.conn.execute("INSERT INTO contacts SELECT ?, member_id FROM contacts WHERE trip_id = ?",
                      (new_id, trip["id"]))
    work.record("trip_create", None, new_id)
    return new_id


def update(work, trip_id, body):
    trip = booking.get_trip(work, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled and can't be changed.")
    if booking.has_started(work, trip):
        if {"title", "starts_at", "places", "reserve_limit"} & set(body):
            raise Refused(409, "This trip has already started, so it can't be changed.")
    changes = {}
    if "title" in body:
        changes["title"] = _title(body["title"])
    if "starts_at" in body and body["starts_at"] != trip["starts_at"]:
        changes["starts_at"] = _starts_at(work, body["starts_at"])
    if "places" in body:
        changes["places"] = _places(body["places"])
    if "description" in body:
        changes["description"] = _description(body["description"])
    if "meeting_point" in body:
        changes["meeting_point"] = _meeting_point(body["meeting_point"])
    if "reserve_limit" in body:
        changes["reserve_limit"] = _reserve_limit(body["reserve_limit"])
    contacts = _contacts(work, body["contacts"]) if "contacts" in body else None
    moved = changes.get("starts_at", trip["starts_at"]) != trip["starts_at"]

    # Column names come from the fixed keys above, never from the request.
    for column, value in changes.items():
        work.conn.execute(f"UPDATE trips SET {column} = ? WHERE id = ?", (value, trip_id))
    if contacts is not None:
        work.conn.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
        work.conn.executemany("INSERT INTO contacts VALUES (?, ?)",
                              [(trip_id, member_id) for member_id in contacts])
    work.record("trip_update", None, trip_id)
    if moved:
        # New date: old reminders and offers no longer stand.
        work.conn.execute("DELETE FROM reminded WHERE trip_id = ?", (trip_id,))
        work.conn.execute("UPDATE mail SET done = 1 WHERE trip_id = ? AND kind = 'reminder'",
                          (trip_id,))
        work.conn.execute("UPDATE bookings SET offer_expires_at = NULL, offer_passed = 0 "
                          "WHERE trip_id = ?", (trip_id,))
        _tell_everyone(work, "trip_changed", trip_id)
    booking.allocate(work, trip_id)


def cancel(work, trip_id, reason):
    trip = booking.get_trip(work, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has already been cancelled.")
    if booking.has_started(work, trip):
        raise Refused(409, "This trip has already started, so it can't be cancelled.")
    if not isinstance(reason, str) or len(reason) > 2000:
        raise Refused(400, "The reason must be text of up to 2000 characters.")
    work.conn.execute("UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?",
                      (reason.strip(), trip_id))
    # A reminder still waiting to be sent never arrived, so it is due again if
    # the trip is reopened.
    work.conn.execute("DELETE FROM reminded WHERE trip_id = ? AND member_id IN "
                      "(SELECT member_id FROM mail WHERE trip_id = ? AND kind = 'reminder' "
                      "AND NOT done AND NOT gave_up)", (trip_id, trip_id))
    work.conn.execute("UPDATE mail SET done = 1 WHERE trip_id = ? AND kind IN "
                      "('reminder', 'offer', 'place_free', 'reopened')", (trip_id,))
    booking.clear_offers(work, trip_id)
    work.record("trip_cancel", None, trip_id)
    _tell_everyone(work, "trip_cancelled", trip_id, reason=reason.strip())


def reopen(work, trip_id):
    """Put a cancelled trip back on, with everyone booked as they were."""
    trip = booking.get_trip(work, trip_id)
    if not trip["cancelled"]:
        return
    if booking.has_started(work, trip):
        raise Refused(409, "This trip's start time has passed, so it can't be reopened.")
    work.conn.execute("UPDATE trips SET cancelled = 0, cancel_reason = '' WHERE id = ?",
                      (trip_id,))
    # Nobody should now hear that it was cancelled after hearing it is back on.
    work.conn.execute("UPDATE mail SET done = 1 WHERE trip_id = ? AND kind = 'trip_cancelled'",
                      (trip_id,))
    # People who left the club while it was cancelled don't keep a place. Removal
    # now frees it at once; this covers records from before that.
    work.conn.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id IN "
                      "(SELECT id FROM members WHERE NOT active)", (trip_id,))
    work.record("trip_reopen", None, trip_id)
    _tell_everyone(work, "reopened", trip_id)
    booking.allocate(work, trip_id)


def _tell_everyone(work, kind, trip_id, **values):
    trip = booking.get_trip(work, trip_id)
    for row in work.conn.execute("SELECT member_id FROM bookings WHERE trip_id = ? ORDER BY id",
                                 (trip_id,)).fetchall():
        booking.email(work, kind, row["member_id"], trip, **values)


def short_name(member):
    """'Mary Jane O'Brien' -> 'Mary O.'; a single word is left as it is."""
    words = member["name"].split()
    if member["erased"] or len(words) < 2:
        return member["name"]
    return f"{words[0]} {words[-1][0]}."


def _people(work, trip_id, status):
    return work.conn.execute(
        "SELECT b.member_id, b.guest_name, b.offer_expires_at, m.name, m.phone, m.erased "
        "FROM bookings b JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id", (trip_id, status)).fetchall()


def _mine(work, trip):
    row = booking.find_booking(work, trip["id"], work.actor["id"])
    me = {"status": "none", "position": None, "guest_name": None,
          "offer_expires_at": None, "can_accept": False}
    if row is None:
        return me
    me.update(status=row["status"], guest_name=row["guest_name"])
    if row["status"] == booking.WAITING:
        me["position"] = booking.position(work, row)
        is_open = not trip["cancelled"] and not booking.has_started(work, trip)
        if is_open and booking.has_offer(work, row):
            me.update(status="offered", offer_expires_at=row["offer_expires_at"],
                      can_accept=True)
    return me


def view(work, trip_id, detail=True):
    """One trip as the person asking may see it. detail=False is the list view."""
    trip = booking.get_trip(work, trip_id)
    organiser = bool(work.actor["organiser"])
    shown = {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
        "places": trip["places"], "places_taken": booking.places_taken(work, trip_id),
        "description": trip["description"], "meeting_point": trip["meeting_point"],
        "reserve_limit": trip["reserve_limit"],
        "cancelled": bool(trip["cancelled"]),
        "cancel_reason": trip["cancel_reason"],
        "contacts": [{"member_id": r["id"], "name": r["name"]} for r in work.conn.execute(
            "SELECT m.id, m.name FROM contacts c JOIN members m ON m.id = c.member_id "
            "WHERE c.trip_id = ? ORDER BY m.id", (trip_id,))],
        "me": _mine(work, trip),
    }
    if organiser:
        shown["waiting_count"] = sum(booking.size(b) for b in
                                     booking.bookings(work, trip_id, booking.WAITING))
    if organiser and detail:
        def full(person):
            return {"member_id": person["member_id"], "name": person["name"],
                    "phone": person["phone"], "guest_name": person["guest_name"]}
        shown["going"] = [full(p) for p in _people(work, trip_id, booking.GOING)]
        shown["waiting"] = [dict(full(p), offer_expires_at=p["offer_expires_at"])
                            for p in _people(work, trip_id, booking.WAITING)]
    elif shown["me"]["status"] == booking.GOING:
        shown["going"] = [
            {"name": short_name(p) + (" + guest" if p["guest_name"] else "")}
            for p in _people(work, trip_id, booking.GOING)
            if p["member_id"] != work.actor["id"]]
    return shown


def listing(work, include_past):
    rows = work.conn.execute(
        "SELECT id FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
        (include_past, format_time(work.now))).fetchall()
    return [view(work, row["id"], detail=False) for row in rows]


def stats(work):
    """The committee's numbers. Upcoming means not started and not cancelled."""
    upcoming = "FROM trips t WHERE t.starts_at > ? AND NOT t.cancelled"
    booked = ("FROM bookings b JOIN trips t ON t.id = b.trip_id "
              "WHERE t.starts_at > ? AND NOT t.cancelled AND b.status = ?")
    now = format_time(work.now)

    def number(query, *values):
        return work.conn.execute(query, values).fetchone()[0]

    return {
        "members": number("SELECT COUNT(*) FROM members WHERE active"),
        "upcoming_trips": number(f"SELECT COUNT(*) {upcoming}", now),
        "places": number(f"SELECT COALESCE(SUM(t.places), 0) {upcoming}", now),
        # A booking with a guest takes two places, as in booking.size().
        "places_taken": number(
            f"SELECT COALESCE(SUM(CASE WHEN b.guest_name <> '' THEN 2 ELSE 1 END), 0) {booked}",
            now, booking.GOING),
        "waiting": number(f"SELECT COUNT(*) {booked}", now, booking.WAITING),
    }


def mine(work):
    """The caller's bookings on trips still to come, soonest first."""
    rows = work.conn.execute(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id "
        "WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled "
        "ORDER BY t.starts_at, t.id", (work.actor["id"], format_time(work.now))).fetchall()
    shown = []
    for trip in rows:
        me = _mine(work, trip)
        entry = {key: trip[key] for key in ("id", "title", "starts_at", "meeting_point")}
        entry["status"] = me["status"]
        if me["status"] != booking.GOING:
            entry["position"] = me["position"]
        shown.append(entry)
    return shown
