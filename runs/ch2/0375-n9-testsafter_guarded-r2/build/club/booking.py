"""The rules for places and waiting lists.

Every function runs inside a database transaction. After anything that may free
or fill a place, `settle()` moves the waiting list on.
"""

from datetime import datetime, time, timedelta, timezone

from . import clock, notify
from .db import all_rows, one
from .errors import Refused


def size(signup):
    """Places a booking needs: the member, plus their guest if any."""
    return 2 if signup["guest_name"] else 1


def get_trip(conn, trip_id):
    trip = one(conn, "SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused("not_found", "There is no such trip.")
    return trip


def get_signup(conn, trip_id, member_id):
    return one(conn, "SELECT * FROM signups WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def waiting_list(conn, trip_id):
    return all_rows(conn, "SELECT * FROM signups WHERE trip_id = ? AND status = 'waiting'"
                          " ORDER BY seq", trip_id)


def places_taken(conn, trip_id):
    rows = all_rows(conn, "SELECT * FROM signups WHERE trip_id = ? AND status = 'going'", trip_id)
    return sum(size(row) for row in rows)


def free_places(conn, trip):
    """Negative when the organiser has cut places below the number going."""
    return trip["places"] - places_taken(conn, trip["id"])


def position(conn, signup):
    ids = [row["member_id"] for row in waiting_list(conn, signup["trip_id"])]
    return ids.index(signup["member_id"]) + 1


def has_started(trip, now):
    return trip["starts_at"] <= clock.stamp(now)


def hours_before(trip, hours, now):
    return now >= clock.parse(trip["starts_at"]) - timedelta(hours=hours)


def in_late_window(app, trip, now):
    return hours_before(trip, app.settings["late_window_hours"], now)


def can_accept(app, conn, trip, signup, now):
    return (
        signup["status"] == "waiting"
        and not trip["cancelled"]
        and not has_started(trip, now)
        and in_late_window(app, trip, now)
        and size(signup) <= free_places(conn, trip)
    )


def status_of(app, conn, trip, member_id, now):
    """The reply to a sign-up or drop-out."""
    signup = get_signup(conn, trip["id"], member_id)
    if signup is None:
        return {"status": "not_going"}
    if signup["status"] == "going":
        return {"status": "going"}
    reply = {"status": "waiting", "position": position(conn, signup)}
    if can_accept(app, conn, trip, signup, now):
        reply["place_free"] = True
    return reply


def record(conn, now, by_id, action, member_id=None, trip_id=None):
    conn.execute("INSERT INTO log (at, by_id, action, member_id, trip_id) VALUES (?,?,?,?,?)",
                 (clock.stamp(now), by_id, action, member_id, trip_id))


def news_for_contacts(app, conn, trip, now, news, about=None):
    """Tell the contacts, but only when the trip is close."""
    if hours_before(trip, app.settings["contact_notice_days"] * 24, now):
        notify.contacts(app, conn, "contact_news", trip, news, about)


def check_open(trip, now):
    if trip["cancelled"]:
        raise Refused("trip_cancelled", "This trip has been cancelled.")
    if has_started(trip, now):
        raise Refused("trip_started", "This trip has already started.")


def check_signups_open(app, trip, now):
    """Refuse once the start is nearer than `signup_closes_hours` (0: never early)."""
    seconds_left = (clock.parse(trip["starts_at"]) - now).total_seconds()
    # Compared as numbers: a very large setting would overflow a timedelta.
    if seconds_left < app.settings["signup_closes_hours"] * 3600:
        raise Refused("signups_closed", "Sign-ups for this trip have closed.")


def check_waiting_room(conn, trip):
    """Refuse a new booking on a waiting list that is at the trip's limit."""
    limit = trip["reserve_limit"]
    if limit is None or len(waiting_list(conn, trip["id"])) < limit:
        return
    raise Refused("waiting_list_full", "This trip has no waiting list." if limit == 0
                  else "The waiting list for this trip is full.")


def guest_line(guest_name):
    return f"Your guest {guest_name} is included." if guest_name else ""


def sign_up(app, conn, trip_id, member_id, guest_name, actor_id, now):
    trip = get_trip(conn, trip_id)
    check_open(trip, now)
    signup = get_signup(conn, trip_id, member_id)
    if guest_name and app.settings["guest_limit"] < 1:
        raise Refused("guest_limit", "Guests cannot be brought on trips.")
    # A new booking or a new guest adds to the numbers. Repeating a sign-up does not.
    if signup is None or (guest_name and not signup["guest_name"]):
        check_signups_open(app, trip, now)

    if signup is None:
        needed = 2 if guest_name else 1
        # Late on, a free place belongs to the waiting list while anyone is on it.
        reserved = in_late_window(app, trip, now) and waiting_list(conn, trip_id)
        status = "going" if needed <= free_places(conn, trip) and not reserved else "waiting"
        if status == "waiting":
            check_waiting_room(conn, trip)
        conn.execute("INSERT INTO signups (trip_id, member_id, status, guest_name)"
                     " VALUES (?,?,?,?)", (trip_id, member_id, status, guest_name))
        record(conn, now, actor_id, "signed_up", member_id, trip_id)
        extra = {"news": guest_line(guest_name)}
        if status == "waiting":
            extra["position"] = position(conn, get_signup(conn, trip_id, member_id))
        notify.member(app, conn, status, member_id, trip, **extra)
    elif guest_name:
        add_guest(app, conn, trip, signup, guest_name, actor_id, now)

    settle(app, conn, trip_id, now, actor_id)
    return status_of(app, conn, get_trip(conn, trip_id), member_id, now)


def add_guest(app, conn, trip, signup, guest_name, actor_id, now):
    if signup["guest_name"]:
        if signup["guest_name"].casefold() == guest_name.casefold():
            return
        raise Refused("guest_limit", "Only one guest can be brought on a trip.")
    if signup["status"] == "going":
        reserved = in_late_window(app, trip, now) and waiting_list(conn, trip["id"])
        if free_places(conn, trip) < 1 or reserved:
            raise Refused("no_room_for_guest", "There is no free place for a guest. "
                          "Your own booking has not changed.")
    # Clearing `offered` stops a "place has gone" email caused by their own change.
    conn.execute("UPDATE signups SET guest_name = ?, offered = 0 WHERE seq = ?",
                 (guest_name, signup["seq"]))
    record(conn, now, actor_id, "guest_added", signup["member_id"], trip["id"])
    news = f"Your guest {guest_name} has been added."
    if signup["status"] == "waiting":
        news += " You are both on the waiting list until there are two places."
    notify.member(app, conn, "guest_added", signup["member_id"], trip, news=news)


def drop_out(app, conn, trip_id, member_id, guest_only, actor_id, now):
    """Dropping out when not on the trip succeeds and changes nothing."""
    trip = get_trip(conn, trip_id)
    check_open(trip, now)
    signup = get_signup(conn, trip_id, member_id)
    if signup is not None and not (guest_only and not signup["guest_name"]):
        about = one(conn, "SELECT * FROM members WHERE id = ?", member_id)
        if guest_only:
            conn.execute("UPDATE signups SET guest_name = NULL WHERE seq = ?", (signup["seq"],))
            action, kind = "guest_removed", "guest_removed"
            news = f"{about['name']} is no longer bringing a guest."
        else:
            conn.execute("DELETE FROM signups WHERE seq = ?", (signup["seq"],))
            action, kind = "dropped_out", "dropped_out"
            news = f"{about['name']} has dropped out."
        record(conn, now, actor_id, action, member_id, trip_id)
        notify.member(app, conn, kind, member_id, trip)
        if signup["status"] == "going":
            news_for_contacts(app, conn, trip, now, news, about)
        settle(app, conn, trip_id, now, actor_id)
    return status_of(app, conn, get_trip(conn, trip_id), member_id, now)


def accept(app, conn, trip_id, member_id, actor_id, now):
    trip = get_trip(conn, trip_id)
    check_open(trip, now)
    signup = get_signup(conn, trip_id, member_id)
    if signup is None:
        raise Refused("not_waiting", "You are not on the waiting list for this trip.")
    if signup["status"] == "going":
        return {"status": "going"}
    if not can_accept(app, conn, trip, signup, now):
        raise Refused("place_gone", "Sorry, there is no free place to accept. "
                      "You are still on the waiting list.")
    take_place(app, conn, trip, signup, "accepted", "going", actor_id, now)
    settle(app, conn, trip_id, now, actor_id)
    return {"status": "going"}


def take_place(app, conn, trip, signup, action, mail_kind, actor_id, now):
    member_id = signup["member_id"]
    conn.execute("UPDATE signups SET status = 'going', offered = 0 WHERE seq = ?", (signup["seq"],))
    record(conn, now, actor_id, action, member_id, trip["id"])
    notify.member(app, conn, mail_kind, member_id, trip, news=guest_line(signup["guest_name"]))
    about = one(conn, "SELECT * FROM members WHERE id = ?", member_id)
    news_for_contacts(app, conn, trip, now,
                      f"{about['name']} has got a place from the waiting list.", about)


def settle(app, conn, trip_id, now, actor_id=None):
    """Bring a trip's waiting list up to date. Safe to call at any time."""
    trip = get_trip(conn, trip_id)
    if trip["cancelled"] or has_started(trip, now):
        return
    late = in_late_window(app, trip, now)
    free = free_places(conn, trip)
    newly_offered = False
    for signup in waiting_list(conn, trip_id):
        fits = size(signup) <= free
        if fits and not late:
            # Someone who does not fit is passed over but keeps their spot.
            take_place(app, conn, trip, signup, "promoted", "promoted", actor_id, now)
            free -= size(signup)
        elif fits and not signup["offered"]:
            conn.execute("UPDATE signups SET offered = 1 WHERE seq = ?", (signup["seq"],))
            notify.member(app, conn, "place_offered", signup["member_id"], trip)
            newly_offered = True
        elif not fits and signup["offered"]:
            conn.execute("UPDATE signups SET offered = 0 WHERE seq = ?", (signup["seq"],))
            notify.member(app, conn, "place_taken", signup["member_id"], trip)

    if newly_offered and not trip["offer_open"]:
        news_for_contacts(app, conn, trip, now,
                          "A place is free and has been offered to the waiting list.")
    # The WHERE clauses avoid a disk write on every tick when nothing changed.
    offer_open = any(row["offered"] for row in waiting_list(conn, trip_id))
    conn.execute("UPDATE trips SET offer_open = ? WHERE id = ? AND offer_open != ?",
                 (offer_open, trip_id, offer_open))

    if free <= 0 and trip["empty_alert_sent"]:
        conn.execute("UPDATE trips SET empty_alert_sent = 0 WHERE id = ?", (trip_id,))
    elif (free > 0 and late and not trip["empty_alert_sent"] and waiting_list(conn, trip_id)
          and hours_before(trip, app.settings["empty_place_alert_hours"], now)):
        notify.contacts(app, conn, "empty_place", trip)
        conn.execute("UPDATE trips SET empty_alert_sent = 1 WHERE id = ?", (trip_id,))


def reminder_due(app, starts_at):
    zone = app.settings["zone"]
    start = clock.parse(starts_at)
    day = start.astimezone(zone).date() - timedelta(days=app.settings["reminder_days"])
    due = datetime.combine(day, time(app.settings["reminder_hour"]), zone).astimezone(timezone.utc)
    # With reminder_days 0 the hour could fall after an early start.
    return min(due, start - timedelta(hours=1))


def tick(app, conn, now):
    """All timed work. Each piece is flagged when done, so it happens once,
    including anything that fell due while the server was stopped."""
    trips = all_rows(conn, "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?",
                     clock.stamp(now))
    for trip in trips:
        settle(app, conn, trip["id"], now)
        if now < reminder_due(app, trip["starts_at"]):
            continue
        for signup in all_rows(conn, "SELECT * FROM signups WHERE trip_id = ? AND"
                               " status = 'going' AND reminded = 0 ORDER BY seq", trip["id"]):
            notify.member(app, conn, "reminder", signup["member_id"], trip)
            conn.execute("UPDATE signups SET reminded = 1 WHERE seq = ?", (signup["seq"],))
