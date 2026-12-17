"""Trips and who is on them: the queries, trip mail and what a reply looks like.

A booking is one member's place ('going') or spot in the queue ('waiting') on a
trip, with their guest if they have one. The queue order is the booking id: first
come, first served. The endpoints are in trip_api.py.
"""

from datetime import timedelta

from .clock import format_local, iso, parse_time
from .members import club_contact


def has_started(trip, now):
    return trip["starts_at"] <= iso(now)


def is_late(trip, now, config):
    """In the late window, free places are offered rather than handed out."""
    return iso(now + timedelta(hours=config.late_window_hours)) >= trip["starts_at"]


def bookings(conn, trip_id):
    """Every booking on the trip with its member's details, in joining order."""
    return conn.execute(
        "SELECT b.member_id, b.status, b.guest_name, m.name, m.email, m.phone,"
        " m.active FROM bookings b JOIN members m ON m.id = b.member_id"
        " WHERE b.trip_id = ? ORDER BY b.id", (trip_id,)).fetchall()


def seats(booking):
    return 2 if booking["guest_name"] else 1


def free_places(trip, on_it):
    """Places nobody has; negative on an over-full trip. `on_it` from bookings()."""
    return trip["places"] - sum(seats(b) for b in on_it if b["status"] == "going")


def is_offered(trip, booking, on_it, now, config):
    """Whether this waiting booking may accept a place now."""
    return (booking["status"] == "waiting" and not trip["cancelled"]
            and not has_started(trip, now) and is_late(trip, now, config)
            and seats(booking) <= free_places(trip, on_it))


def _contacts(conn, trip_id):
    return conn.execute(
        "SELECT m.id, m.name, m.email FROM trip_contacts c"
        " JOIN members m ON m.id = c.member_id WHERE c.trip_id = ? ORDER BY c.rowid",
        (trip_id,)).fetchall()


def set_contacts(conn, trip_id, member_ids):
    conn.execute("DELETE FROM trip_contacts WHERE trip_id = ?", (trip_id,))
    conn.executemany("INSERT INTO trip_contacts (trip_id, member_id) VALUES (?, ?)",
                     [(trip_id, member_id) for member_id in member_ids])


def contact_ids(conn, trip_id):
    return [row["id"] for row in _contacts(conn, trip_id)]


def remove_contact(app, conn, member_id):
    """Hook: someone switched off or no longer an organiser is nobody's contact."""
    conn.execute("DELETE FROM trip_contacts WHERE member_id = ?", (member_id,))


def reply_to(conn, config, trip_id):
    """Where replies to this trip's mail go."""
    addresses = [row["email"] for row in _contacts(conn, trip_id)]
    return addresses or [club_contact(conn, config)]


def mail_values(config, trip):
    """The template placeholders that describe the trip."""
    return {"title": trip["title"],
            "starts_at": format_local(parse_time(trip["starts_at"]), config.zone)}


def mail_everyone_on(app, conn, trip, kind):
    """Email everyone going or waiting on `trip` (a row, as it now is)."""
    values = mail_values(app.config, trip)
    replies = reply_to(conn, app.config, trip["id"])
    for booking in bookings(conn, trip["id"]):
        if booking["active"]:
            app.mailer.queue(conn, booking["email"], kind,
                             {**values, "name": booking["name"]}, reply_to=replies)


def short_name(name):
    """How members see each other: 'Mary O.'; a single name is left as it is."""
    parts = name.split()
    return name if len(parts) < 2 else f"{parts[0]} {parts[-1][0]}."


def view(app, conn, trip, viewer, detail=False):
    """The trip as `viewer` (a members.Member) may see it.

    `detail` adds who is coming: everything for organisers, short names for a
    member with a place. Phone numbers are for organisers only.
    """
    on_it = bookings(conn, trip["id"])
    going = [b for b in on_it if b["status"] == "going"]
    waiting = [b for b in on_it if b["status"] == "waiting"]
    mine = next((b for b in on_it if b["member_id"] == viewer.id), None)
    me = {"status": mine["status"] if mine else "none"}
    if mine and is_offered(trip, mine, on_it, app.clock.now(), app.config):
        me["status"] = "offered"
    elif me["status"] == "waiting":
        me["position"] = waiting.index(mine) + 1
    reply = {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
        "places": trip["places"], "places_taken": sum(map(seats, going)),
        "cancelled": bool(trip["cancelled"]),
        "contacts": [{"member_id": c["id"], "name": c["name"]}
                     for c in _contacts(conn, trip["id"])],
        "me": me,
    }
    if viewer.organiser:
        reply["waiting_count"] = sum(map(seats, waiting))
        if detail:
            for key, group in (("going", going), ("waiting", waiting)):
                reply[key] = [{name: b[name] for name in
                               ("member_id", "name", "phone", "guest_name")}
                              for b in group]
    elif detail and me["status"] == "going":
        reply["going"] = [
            {"name": short_name(b["name"]) + (" + guest" if b["guest_name"] else "")}
            for b in going if b is not mine]
    return reply
