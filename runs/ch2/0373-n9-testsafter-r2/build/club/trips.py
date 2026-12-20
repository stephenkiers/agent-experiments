"""Trips, bookings, the waiting list and timed emails.

Every function here expects to be called inside app.transaction().
"""
import datetime as dt

from .core import DAY, HOUR, Refused, bad, iso, parse_time


def seats(booking):
    """Places a booking needs: the member, plus their guest if any."""
    return 2 if booking["guest_name"] else 1


def bookings(app, trip_id, status):
    return app.db.execute("SELECT * FROM bookings WHERE trip_id=? AND status=? ORDER BY seq",
                          (trip_id, status)).fetchall()


def booking_of(app, trip_id, member_id):
    return app.db.execute("SELECT * FROM bookings WHERE trip_id=? AND member_id=?",
                          (trip_id, member_id)).fetchone()


def places_taken(app, trip_id):
    return sum(seats(b) for b in bookings(app, trip_id, "going"))


def free_places(app, trip):
    return trip["places"] - places_taken(app, trip["id"])


def is_open(app, trip):
    return not trip["cancelled"] and trip["starts_at"] > app.now()


def in_late_window(app, trip):
    """Close to the start, freed places are offered round instead of handed out."""
    return trip["starts_at"] - app.now() <= app.config["late_window_hours"] * HOUR


def require_trip(app, trip_id):
    trip = app.trip(trip_id)
    if trip is None:
        raise Refused(404, "not_found", "There is no such trip.")
    return trip


def require_open(app, trip):
    if trip["starts_at"] <= app.now():
        raise Refused(409, "trip_started", "This trip has already started.")
    if trip["cancelled"]:
        raise Refused(409, "trip_cancelled", "This trip has been cancelled.")


def require_signups_open(app, trip):
    """Refuse new sign-ups and new guests too close to the start, if the club has set a limit."""
    hours = app.config["signup_closes_hours"]
    if hours > 0 and trip["starts_at"] - app.now() < hours * HOUR:
        raise Refused(409, "signup_closed",
                      f"Sign-ups for this trip have closed. They close {hours} "
                      f"hour{'' if hours == 1 else 's'} before it starts.")


# --- news for organisers ---

def tell_contacts(app, trip, kind, news, member_name=""):
    """Email the trip's contacts, or the club address if the trip has none."""
    contacts = app.db.execute(
        "SELECT m.* FROM contacts c JOIN members m ON m.id=c.member_id WHERE c.trip_id=?",
        (trip["id"],)).fetchall()
    for member in contacts:
        app.mailer.queue(kind, member, trip, news=news, member_name=member_name)
    if not contacts:
        app.mailer.queue(kind, to=app.config["club_contact"], trip=trip, news=news,
                         name="organiser", member_name=member_name)


def late_news(app, trip, news, member_name=""):
    """Tell the contacts about changes close to the trip, so they can phone people."""
    if trip["starts_at"] - app.now() <= app.config["contact_notice_days"] * DAY:
        tell_contacts(app, trip, "contact_news", news, member_name)


# --- the waiting list ---

def give_place(app, trip, booking, action, by_id=None):
    member = app.member(booking["member_id"])
    app.db.execute("UPDATE bookings SET status='going', offered=0 WHERE seq=?", (booking["seq"],))
    app.record(action, by_id, member["id"], trip["id"])
    app.mailer.queue("promoted", member, trip)
    late_news(app, trip, f"{member['name']} has got a place from the waiting list.", member["name"])


def settle(app, trip_id, joiner=None):
    """Bring the waiting list up to date with the free places.

    Away from the start, waiting people move up in order; someone who needs two places
    is passed over while only one is free. In the late window everyone who would fit is
    offered the place instead. `joiner` is a member signing up in this same request:
    they are answered directly, so get no "you've been moved up" email.
    """
    trip = app.trip(trip_id)
    if not is_open(app, trip):
        return
    free = free_places(app, trip)
    late = in_late_window(app, trip)
    newly_offered = []
    for b in bookings(app, trip_id, "waiting"):
        fits = seats(b) <= free
        if fits and not late:
            if b["member_id"] == joiner:
                app.db.execute("UPDATE bookings SET status='going' WHERE seq=?", (b["seq"],))
            else:
                give_place(app, trip, b, "promoted")
            free -= seats(b)
        elif fits and not b["offered"]:
            app.db.execute("UPDATE bookings SET offered=1 WHERE seq=?", (b["seq"],))
            member = app.member(b["member_id"])
            app.mailer.queue("place_offered", member, trip)
            newly_offered.append(member["name"])
        elif not fits and b["offered"]:
            app.db.execute("UPDATE bookings SET offered=0 WHERE seq=?", (b["seq"],))
            app.mailer.queue("place_taken", app.member(b["member_id"]), trip)
    if newly_offered:
        names = ", ".join(newly_offered)
        late_news(app, trip, f"A free place has been offered to: {names}.", names)


# --- timed emails ---

def reminder_due(app, trip):
    day = app.local(trip["starts_at"]).date() - dt.timedelta(days=app.config["reminder_days"])
    due = dt.datetime.combine(day, dt.time(app.config["reminder_hour"]), app.config["tz"])
    # With reminder_days 0, an early trip must still be reminded before it starts.
    return min(due.timestamp(), trip["starts_at"] - HOUR)


def send_due(app, trip_id):
    """Send any reminder or empty-place alert whose time has come."""
    trip = app.trip(trip_id)
    if not is_open(app, trip):
        return
    now = app.now()
    if now >= reminder_due(app, trip):
        for b in bookings(app, trip_id, "going"):
            key = (trip_id, b["member_id"])
            if app.db.execute("INSERT OR IGNORE INTO reminders VALUES (?,?)", key).rowcount:
                app.mailer.queue("reminder", app.member(b["member_id"]), trip)
    if (not trip["empty_alert_sent"]
            and trip["starts_at"] - now <= app.config["empty_place_alert_hours"] * HOUR
            and free_places(app, trip) > 0 and bookings(app, trip_id, "waiting")):
        app.db.execute("UPDATE trips SET empty_alert_sent=1 WHERE id=?", (trip_id,))
        tell_contacts(app, trip, "empty_place",
                      "There is still an empty place on this trip and people are waiting. "
                      "You may want to phone them.")


def refresh(app, trip_id, joiner=None):
    settle(app, trip_id, joiner)
    send_due(app, trip_id)


# --- bookings ---

def position(app, booking):
    return app.db.execute(
        "SELECT COUNT(*) FROM bookings WHERE trip_id=? AND status='waiting' AND seq<=?",
        (booking["trip_id"], booking["seq"])).fetchone()[0]


def state(app, trip_id, member_id):
    """The reply to a sign-up or drop-out."""
    b = booking_of(app, trip_id, member_id)
    if b is None:
        return {"status": "not_going"}
    if b["status"] == "going":
        return {"status": "going"}
    reply = {"status": "waiting", "position": position(app, b)}
    if b["offered"]:
        reply["place_free"] = True
    return reply


def clean_guest_name(value):
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > 100:
        raise bad("guest_name must be your guest's name.")
    return " ".join(value.split())


def sign_up(app, trip_id, member, actor, guest_name):
    trip = require_trip(app, trip_id)
    require_open(app, trip)
    guest_name = clean_guest_name(guest_name)
    if guest_name and app.config["guest_limit"] < 1:
        raise Refused(409, "guest_limit", "Guests can't be brought on trips at the moment.")
    refresh(app, trip_id)
    booking = booking_of(app, trip_id, member["id"])
    if booking is None:
        require_signups_open(app, trip)
        join(app, trip, member, actor, guest_name)
    elif guest_name:
        add_guest(app, trip, booking, member, actor, guest_name)
    return state(app, trip_id, member["id"])


def join(app, trip, member, actor, guest_name):
    trip_id = trip["id"]
    others_waiting = bool(bookings(app, trip_id, "waiting"))
    app.db.execute("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?,?,'waiting',?)",
                   (trip_id, member["id"], guest_name))
    app.record("signed_up", actor["id"], member["id"], trip_id)
    booking = booking_of(app, trip_id, member["id"])
    # In the late window a free place is kept for those already waiting, if there are any.
    if in_late_window(app, trip) and not others_waiting and seats(booking) <= free_places(app, trip):
        app.db.execute("UPDATE bookings SET status='going' WHERE seq=?", (booking["seq"],))
    settle(app, trip_id, joiner=member["id"])
    booking = booking_of(app, trip_id, member["id"])
    limit = trip["reserve_limit"]
    # Refusing undoes the whole transaction, including the booking made above.
    if booking["status"] == "waiting" and limit is not None and len(bookings(app, trip_id, "waiting")) > limit:
        raise Refused(409, "waiting_list_full",
                      "This trip has no waiting list." if limit == 0 else
                      "The waiting list for this trip is full.")
    if booking["status"] == "going":
        app.mailer.queue("going", member, trip)
    else:
        app.mailer.queue("waiting", member, trip, position=position(app, booking))
    send_due(app, trip_id)


def add_guest(app, trip, booking, member, actor, guest_name):
    if booking["guest_name"]:
        if booking["guest_name"].casefold() == guest_name.casefold():
            return
        raise Refused(409, "guest_limit",
                      "You can bring one guest. To change who it is, remove your guest first.")
    require_signups_open(app, trip)
    if booking["status"] == "going":
        kept_for_waiting = in_late_window(app, trip) and bookings(app, trip["id"], "waiting")
        if free_places(app, trip) < 1 or kept_for_waiting:
            raise Refused(409, "no_room_for_guest",
                          "There is no room for a guest on this trip. Your own booking is unchanged.")
    # A waiting member keeps their spot; any offer is worked out again for two.
    app.db.execute("UPDATE bookings SET guest_name=?, offered=0 WHERE seq=?", (guest_name, booking["seq"]))
    app.record("guest_added", actor["id"], member["id"], trip["id"])
    app.mailer.queue("guest_added", member, trip)
    refresh(app, trip["id"])


def drop_out(app, trip_id, member, actor, guest_only=False):
    """Dropping out when not signed up (a double click, say) succeeds and changes nothing."""
    trip = require_trip(app, trip_id)
    require_open(app, trip)
    refresh(app, trip_id)
    booking = booking_of(app, trip_id, member["id"])
    if booking is None or (guest_only and not booking["guest_name"]):
        return state(app, trip_id, member["id"])
    if guest_only:
        app.db.execute("UPDATE bookings SET guest_name=NULL WHERE seq=?", (booking["seq"],))
        app.record("guest_removed", actor["id"], member["id"], trip_id)
        app.mailer.queue("guest_removed", member, trip)
        late_news(app, trip, f"{member['name']} is no longer bringing a guest.", member["name"])
    else:
        remove_booking(app, trip, booking, member, actor)
        app.mailer.queue("dropped_out", member, trip)
    refresh(app, trip_id)
    return state(app, trip_id, member["id"])


def remove_booking(app, trip, booking, member, actor):
    app.db.execute("DELETE FROM bookings WHERE seq=?", (booking["seq"],))
    app.record("dropped_out", actor["id"], member["id"], trip["id"])
    what = "dropped out, giving up their place" if booking["status"] == "going" else "left the waiting list"
    late_news(app, trip, f"{member['name']} has {what}.", member["name"])


def accept(app, trip_id, member, actor):
    trip = require_trip(app, trip_id)
    require_open(app, trip)
    refresh(app, trip_id)
    booking = booking_of(app, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "not_waiting", "You are not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        if not booking["offered"]:
            raise Refused(409, "place_gone",
                          "There isn't a free place for you now. You are still on the waiting list.")
        give_place(app, trip, booking, "accepted", actor["id"])
        refresh(app, trip_id)
    return {"status": "going"}


# --- setting trips up ---

def clean_meeting_point(value):
    """One line: line breaks and runs of spaces become a single space."""
    if not isinstance(value, str):
        raise bad("meeting_point must be text.")
    line = " ".join(value.split())
    if len(line) > 200:
        raise bad("The meeting point is too long (up to 200 characters).")
    return line


def clean_fields(app, body):
    """Check whichever trip fields are present in a create or edit request."""
    fields = {}
    if "title" in body:
        title = body["title"]
        if not isinstance(title, str) or not title.strip() or len(title) > 200:
            raise bad("A trip needs a title (up to 200 characters).")
        fields["title"] = " ".join(title.split())
    if "starts_at" in body:
        try:
            fields["starts_at"] = parse_time(body["starts_at"])
        except (AttributeError, ValueError, OverflowError):
            raise bad("starts_at must be a time such as 2027-05-01T08:00:00Z.")
        if fields["starts_at"] <= app.now():
            raise bad("The start time must be in the future.")
    if "places" in body:
        if type(body["places"]) is not int or not 1 <= body["places"] <= 10000:
            raise bad("places must be a whole number, at least 1.")
        fields["places"] = body["places"]
    if "reserve_limit" in body:
        limit = body["reserve_limit"]
        # The upper bound only keeps the number within what the database can hold.
        if limit is not None and (type(limit) is not int or not 0 <= limit <= 10 ** 9):
            raise bad("reserve_limit must be a whole number, 0 or more, or null for no limit.")
        fields["reserve_limit"] = limit
    if "meeting_point" in body:
        fields["meeting_point"] = clean_meeting_point(body["meeting_point"])
    if "description" in body:
        if not isinstance(body["description"], str) or len(body["description"]) > 5000:
            raise bad("description must be text.")
        fields["description"] = body["description"].strip()
    return fields


def set_contacts(app, trip_id, ids):
    if not isinstance(ids, list) or any(type(i) is not int for i in ids):
        raise bad("contacts must be a list of organiser member ids.")
    for member_id in ids:
        member = app.member(member_id) if 0 < member_id < 2 ** 62 else None
        if member is None or not member["active"] or not member["organiser"]:
            raise bad(f"Member {member_id} is not a current organiser.")
    app.db.execute("DELETE FROM contacts WHERE trip_id=?", (trip_id,))
    app.db.executemany("INSERT INTO contacts VALUES (?,?)", [(trip_id, i) for i in set(ids)])


def create(app, actor, body):
    if not all(name in body for name in ("title", "starts_at", "places")):
        raise bad("A trip needs a title, starts_at and places.")
    fields = clean_fields(app, body)
    columns = ", ".join(fields)  # names come from clean_fields, never from the request
    marks = ", ".join("?" * len(fields))
    trip_id = app.db.execute(f"INSERT INTO trips ({columns}) VALUES ({marks})",
                             list(fields.values())).lastrowid
    set_contacts(app, trip_id, [actor["id"]])
    app.record("trip_created", actor["id"], trip_id=trip_id)
    return {"id": trip_id}


def copy(app, actor, trip_id, body):
    """Set up a new trip from an old one, which may be past or cancelled. Nobody is booked."""
    source = require_trip(app, trip_id)
    if "starts_at" not in body:
        raise bad("A copy needs a starts_at.")
    starts_at = clean_fields(app, {"starts_at": body["starts_at"]})["starts_at"]
    new_id = app.db.execute(
        "INSERT INTO trips (title, starts_at, places, meeting_point, reserve_limit) VALUES (?,?,?,?,?)",
        (source["title"], starts_at, source["places"], source["meeting_point"],
         source["reserve_limit"])).lastrowid
    app.db.execute("INSERT INTO contacts SELECT ?, member_id FROM contacts WHERE trip_id=?",
                   (new_id, trip_id))
    app.record("trip_created", actor["id"], trip_id=new_id)
    return {"id": new_id}


def booked_members(app, trip_id):
    rows = app.db.execute("SELECT member_id FROM bookings WHERE trip_id=? ORDER BY seq", (trip_id,))
    return [app.member(r["member_id"]) for r in rows.fetchall()]


def edit(app, actor, trip_id, body):
    old = require_trip(app, trip_id)
    require_open(app, old)
    fields = clean_fields(app, body)
    if "contacts" in body:
        set_contacts(app, trip_id, body["contacts"])
    for name, value in fields.items():
        app.db.execute(f"UPDATE trips SET {name}=? WHERE id=?", (value, trip_id))
    app.record("trip_changed", actor["id"], trip_id=trip_id)
    if fields.get("starts_at", old["starts_at"]) != old["starts_at"]:
        app.db.execute("DELETE FROM reminders WHERE trip_id=?", (trip_id,))
        app.db.execute("UPDATE trips SET empty_alert_sent=0 WHERE id=?", (trip_id,))
        for member in booked_members(app, trip_id):
            app.mailer.queue("time_changed", member, app.trip(trip_id),
                             old_starts_at=app.format_time(old["starts_at"]))
    refresh(app, trip_id)


def cancel(app, actor, trip_id, reason):
    trip = require_trip(app, trip_id)
    if trip["cancelled"]:
        return
    require_open(app, trip)
    if reason is not None and (not isinstance(reason, str) or len(reason) > 2000):
        raise bad("reason must be text.")
    reason = (reason or "").strip() or None
    app.db.execute("UPDATE trips SET cancelled=1, cancel_reason=? WHERE id=?", (reason, trip_id))
    app.db.execute("UPDATE bookings SET offered=0 WHERE trip_id=?", (trip_id,))
    app.record("trip_cancelled", actor["id"], trip_id=trip_id)
    app.mailer.withdraw("reopened", trip_id)
    for member in booked_members(app, trip_id):
        app.mailer.queue("cancelled", member, trip, reason=reason or "none given")


def reopen(app, actor, trip_id):
    """Put a cancelled trip back on, with the bookings it had."""
    trip = require_trip(app, trip_id)
    if not trip["cancelled"]:
        return
    if trip["starts_at"] <= app.now():
        raise Refused(409, "trip_started",
                      "This trip's start time has passed, so it can't be reopened.")
    app.db.execute("UPDATE trips SET cancelled=0, cancel_reason=NULL WHERE id=?", (trip_id,))
    # Databases from earlier versions can still hold places of members removed since the cancellation.
    app.db.execute("DELETE FROM bookings WHERE trip_id=? AND member_id IN "
                   "(SELECT id FROM members WHERE active=0)", (trip_id,))
    app.record("trip_reopened", actor["id"], trip_id=trip_id)
    # A cancellation that hasn't left yet must not arrive after the news that the trip is on.
    app.mailer.withdraw("cancelled", trip_id)
    trip = app.trip(trip_id)
    for member in booked_members(app, trip_id):
        app.mailer.queue("reopened", member, trip)
    refresh(app, trip_id)


def drop_from_cancelled(app, member, actor):
    """Take a removed member off cancelled trips ahead, so reopening doesn't bring them back."""
    rows = app.db.execute(
        "SELECT b.seq, b.trip_id FROM bookings b JOIN trips t ON t.id=b.trip_id "
        "WHERE b.member_id=? AND t.cancelled=1 AND t.starts_at>?", (member["id"], app.now()))
    for row in rows.fetchall():
        app.db.execute("DELETE FROM bookings WHERE seq=?", (row["seq"],))
        app.record("dropped_out", actor["id"], member["id"], row["trip_id"])


# --- showing trips ---

def short_name(member):
    """'Mary O.', which is all other members see."""
    if member["erased"]:
        return member["name"]
    words = member["name"].split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def view(app, trip, viewer, detail=False):
    trip_id = trip["id"]
    mine = booking_of(app, trip_id, viewer["id"])
    if mine is None:
        me = {"status": "none"}
    elif mine["status"] == "going":
        me = {"status": "going"}
    elif mine["offered"] and is_open(app, trip):
        me = {"status": "offered"}
    else:
        me = {"status": "waiting", "position": position(app, mine)}
    contacts = app.db.execute("SELECT member_id FROM contacts WHERE trip_id=? ORDER BY member_id", (trip_id,))
    result = {
        "id": trip_id, "title": trip["title"], "starts_at": iso(trip["starts_at"]),
        "places": trip["places"], "places_taken": places_taken(app, trip_id),
        "reserve_limit": trip["reserve_limit"],
        "meeting_point": trip["meeting_point"], "description": trip["description"],
        "contacts": [r["member_id"] for r in contacts],
        "cancelled": bool(trip["cancelled"]), "cancel_reason": trip["cancel_reason"], "me": me,
    }
    if not detail:
        return result
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = []
            for b in bookings(app, trip_id, status):
                m = app.member(b["member_id"])
                result[status].append({"member_id": m["id"], "name": m["name"], "phone": m["phone"],
                                       "guest_name": b["guest_name"]})
    elif me["status"] == "going":
        result["going"] = []
        for b in bookings(app, trip_id, "going"):
            m = app.member(b["member_id"])
            if not m["hidden"] or m["id"] == viewer["id"]:
                guest = " + guest" if b["guest_name"] else ""
                result["going"].append({"name": short_name(m) + guest})
    return result


def list_trips(app, viewer, include_past):
    since = -1 if include_past else app.now()
    rows = app.db.execute("SELECT * FROM trips WHERE starts_at>? ORDER BY starts_at, id", (since,))
    return [view(app, trip, viewer) for trip in rows.fetchall()]


def my_trips(app, viewer):
    """The trips ahead that the viewer has a booking on, soonest first."""
    rows = app.db.execute(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id=t.id "
        "WHERE b.member_id=? AND t.cancelled=0 AND t.starts_at>? ORDER BY t.starts_at, t.id",
        (viewer["id"], app.now()))
    result = []
    for trip in rows.fetchall():
        full = view(app, trip, viewer)
        entry = {k: full[k] for k in ("id", "title", "starts_at", "meeting_point")}
        entry["status"] = full["me"]["status"]
        if entry["status"] != "going":
            # view() leaves the position out of an offer, so look it up here.
            entry["position"] = position(app, booking_of(app, trip["id"], viewer["id"]))
        result.append(entry)
    return result


def stats(app):
    """The committee's numbers. Upcoming means not started and not cancelled."""
    ids = upcoming_ids(app)
    return {
        "members": app.db.execute("SELECT COUNT(*) FROM members WHERE active=1").fetchone()[0],
        "upcoming_trips": len(ids),
        "places": sum(app.trip(i)["places"] for i in ids),
        "places_taken": sum(places_taken(app, i) for i in ids),
        "waiting": sum(len(bookings(app, i, "waiting")) for i in ids),
    }


def upcoming_ids(app):
    rows = app.db.execute("SELECT id FROM trips WHERE cancelled=0 AND starts_at>?", (app.now(),))
    return [r["id"] for r in rows.fetchall()]
