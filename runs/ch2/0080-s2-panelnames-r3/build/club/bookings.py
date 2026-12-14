"""Places and the waiting list. Functions expect to run inside a database transaction.

The rules:
* A guest takes a place and never waits without their member.
* Before the late window a freed place goes to the first person waiting who fits.
* In the late window everyone waiting is emailed, and the first to accept gets the place.
* Nobody is thrown off a trip because it is over-full.
"""
from . import members, trips
from .clock import reminder_time
from .errors import conflict


def size(signup):
    return 2 if signup["guest_name"] else 1


def signups(app, trip_id, status):
    return app.db.all(
        "SELECT s.*, m.name, m.email, m.phone FROM signups s JOIN members m ON m.id = s.member_id"
        " WHERE s.trip_id = ? AND s.status = ? ORDER BY s.id", trip_id, status)


def find(app, trip_id, member_id):
    return app.db.one("SELECT * FROM signups WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def places_taken(app, trip_id):
    return sum(size(s) for s in signups(app, trip_id, "going"))


def free_places(app, trip):
    return max(0, trip["places"] - places_taken(app, trip["id"]))


def started(app, trip):
    return app.clock.now() >= trip["starts_at"]


def in_late_window(app, trip):
    return app.clock.now() >= trip["starts_at"] - app.config.late_window_hours * 3600


def require_open(app, trip):
    if trip["cancelled"]:
        raise conflict("trip_cancelled", "This trip has been cancelled.")
    if started(app, trip):
        raise conflict("trip_started", "This trip has already started.")


def standing(app, trip_id, member_id):
    """Where a member is: going, waiting (with position) or none."""
    signup = find(app, trip_id, member_id)
    if not signup:
        return {"status": "none"}
    if signup["status"] == "going":
        return {"status": "going"}
    position = app.db.one("SELECT COUNT(*) FROM signups WHERE trip_id = ? AND status = 'waiting' AND id <= ?",
                          trip_id, signup["id"])[0]
    return {"status": "waiting", "position": position}


def tell(app, kind, trip, member_id, **extra):
    member = members.get(app, member_id)
    signup = find(app, trip["id"], member_id)
    values = {"name": member["name"], **trips.wording(app, trip),
              "guest_name": (signup and signup["guest_name"]) or "none", **extra}
    app.mailer.queue(kind, member["email"], values, trips.reply_to(app, trip["id"]),
                     member_id=member_id, trip=trip)


# -- keeping a trip up to date --

def settle(app, trip_id):
    """Hand out or offer free places, then send any reminders now due. Safe to call at any time."""
    trip = trips.get(app, trip_id)
    if trip["cancelled"] or started(app, trip):
        return
    if in_late_window(app, trip):
        _offer(app, trip)
    else:
        _promote(app, trip)
    _remind(app, trip)


def _promote(app, trip):
    free = free_places(app, trip)
    for signup in signups(app, trip["id"], "waiting"):
        # Someone needing two places is passed over, but keeps their position.
        if size(signup) <= free:
            free -= size(signup)
            app.db.run("UPDATE signups SET status = 'going', offered = 0 WHERE id = ?", signup["id"])
            app.record(None, "promoted", member=signup["email"], trip_id=trip["id"])
            tell(app, "promoted", trip, signup["member_id"])
    if trip["announced"]:  # the trip has been moved out of its late window
        app.db.run("UPDATE trips SET announced = 0 WHERE id = ?", trip["id"])
        app.db.run("UPDATE signups SET offered = 0 WHERE trip_id = ?", trip["id"])


def _offer(app, trip):
    free = free_places(app, trip)
    newly_freed = free > trip["announced"]
    if free:
        for signup in signups(app, trip["id"], "waiting"):
            if newly_freed or not signup["offered"]:
                app.db.run("UPDATE signups SET offered = 1 WHERE id = ?", signup["id"])
                tell(app, "offer", trip, signup["member_id"])
    else:
        app.db.run("UPDATE signups SET offered = 0 WHERE trip_id = ?", trip["id"])
    if free != trip["announced"]:
        app.db.run("UPDATE trips SET announced = ? WHERE id = ?", free, trip["id"])


def _remind(app, trip):
    due = reminder_time(trip["starts_at"], app.config.reminder_days, app.config.reminder_hour, app.config.zone)
    if app.clock.now() < due:
        return
    unsent = app.db.all(
        "SELECT member_id FROM signups WHERE trip_id = ? AND status = 'going' AND member_id NOT IN"
        " (SELECT member_id FROM reminders WHERE trip_id = ?) ORDER BY id", trip["id"], trip["id"])
    for row in unsent:
        app.db.run("INSERT INTO reminders VALUES (?, ?)", trip["id"], row["member_id"])
        tell(app, "reminder", trip, row["member_id"])


# -- what members (or organisers for them) do --

def sign_up(app, actor, member, trip_id, guest_name):
    settle(app, trip_id)
    trip = trips.get(app, trip_id)
    require_open(app, trip)
    if guest_name is not None:
        guest_name = members.clean_text(guest_name, "guest's name", limit=100)
    signup = find(app, trip_id, member["id"])
    if signup:
        if guest_name is not None and guest_name != signup["guest_name"]:
            _set_guest(app, actor, member, trip, signup, guest_name)
    else:
        _join(app, actor, member, trip, guest_name)
    settle(app, trip_id)
    return standing(app, trip_id, member["id"])


def _check_guests_allowed(app):
    if not app.config.guest_limit:
        raise conflict("guests_not_allowed", "Guests cannot be brought on trips.")


def _join(app, actor, member, trip, guest_name):
    if guest_name is not None:
        _check_guests_allowed(app)
    fits = (2 if guest_name else 1) <= free_places(app, trip)
    # In the late window, a free place belongs first to those already waiting for it.
    if in_late_window(app, trip) and signups(app, trip["id"], "waiting"):
        fits = False
    status = "going" if fits else "waiting"
    app.db.run("INSERT INTO signups (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
               trip["id"], member["id"], status, guest_name)
    app.record(actor, "signed_up", member=member["email"], trip_id=trip["id"])
    if fits:
        tell(app, "signed_up", trip, member["id"])
    else:
        tell(app, "waiting", trip, member["id"],
             position=standing(app, trip["id"], member["id"])["position"])


def _set_guest(app, actor, member, trip, signup, guest_name):
    adding = not signup["guest_name"]
    if adding:
        _check_guests_allowed(app)
        if signup["status"] == "waiting":
            raise conflict("no_place_free", "A guest cannot be added while you are on the waiting list. "
                                            "Your booking has not changed.")
        someone_could_take_it = in_late_window(app, trip) and signups(app, trip["id"], "waiting")
        if not free_places(app, trip) or someone_could_take_it:
            raise conflict("no_place_free", "There is no free place for a guest. Your booking has not changed.")
    app.db.run("UPDATE signups SET guest_name = ? WHERE id = ?", guest_name, signup["id"])
    app.record(actor, "guest_added" if adding else "guest_changed", member=member["email"], trip_id=trip["id"])
    tell(app, "guest_changed", trip, member["id"])


def remove_guest(app, actor, member, trip_id):
    settle(app, trip_id)
    trip = trips.get(app, trip_id)
    signup = find(app, trip_id, member["id"])
    if signup and signup["guest_name"]:
        require_open(app, trip)
        app.db.run("UPDATE signups SET guest_name = NULL WHERE id = ?", signup["id"])
        app.record(actor, "guest_removed", member=member["email"], trip_id=trip_id)
        tell(app, "guest_changed", trip, member["id"], guest_name="none")
        settle(app, trip_id)
    return standing(app, trip_id, member["id"])


def drop_out(app, actor, member, trip_id):
    """Dropping out of a trip you are not on succeeds and changes nothing (people click twice)."""
    settle(app, trip_id)
    trip = trips.get(app, trip_id)
    signup = find(app, trip_id, member["id"])
    if signup:
        require_open(app, trip)
        tell(app, "dropped_out", trip, member["id"])
        _leave(app, actor, member, trip, signup)
    return {"status": "none"}


def release_all(app, actor, member):
    """Free a switched-off member's places on future trips. They are not emailed."""
    rows = app.db.all(
        "SELECT t.id FROM trips t JOIN signups s ON s.trip_id = t.id"
        " WHERE s.member_id = ? AND NOT t.cancelled AND t.starts_at > ?", member["id"], app.clock.now())
    for row in rows:
        trip = trips.get(app, row["id"])
        _leave(app, actor, member, trip, find(app, trip["id"], member["id"]))


def _leave(app, actor, member, trip, signup):
    app.db.run("DELETE FROM signups WHERE id = ?", signup["id"])
    app.record(actor, "dropped_out", member=member["email"], trip_id=trip["id"])
    if signup["status"] == "going" and in_late_window(app, trip):
        _warn_contacts(app, trip, member)
    settle(app, trip["id"])


def _warn_contacts(app, trip, dropped):
    """A late drop-out: the trip's contacts may want to phone people on the waiting list."""
    contacts = trips.contacts(app, trip["id"])
    recipients = [(c["email"], c["name"], c["id"]) for c in contacts]
    if not recipients:
        recipients = [(members.club_contact(app), "organiser", None)]
    waiting = signups(app, trip["id"], "waiting")
    for email, name, member_id in recipients:
        lines = [s["name"] + (f" (with guest {s['guest_name']})" if s["guest_name"] else "")
                 # Phone numbers go to organisers only.
                 + (f", {s['phone']}" if s["phone"] and member_id else "") for s in waiting]
        app.mailer.queue("late_dropout", email,
                         {"name": name, **trips.wording(app, trip), "dropped_name": dropped["name"],
                          "waiting_list": "\n".join(lines) or "Nobody is waiting."},
                         trips.reply_to(app, trip["id"]), member_id=member_id, trip=trip)


def accept(app, actor, member, trip_id):
    settle(app, trip_id)
    trip = trips.get(app, trip_id)
    require_open(app, trip)
    signup = find(app, trip_id, member["id"])
    if not signup:
        raise conflict("not_waiting", "You are not on the waiting list for this trip.")
    if signup["status"] == "going":
        return {"status": "going"}
    free = free_places(app, trip)
    if not free or not in_late_window(app, trip):
        raise conflict("no_place_free", "There is no place free to accept. You are still on the waiting list.")
    loses_guest = size(signup) > free  # one place: the member takes it alone, as a guest never waits
    app.db.run("UPDATE signups SET status = 'going', offered = 0, guest_name = ? WHERE id = ?",
               None if loses_guest else signup["guest_name"], signup["id"])
    app.record(actor, "accepted", member=member["email"], trip_id=trip_id)
    tell(app, "promoted", trip, member["id"])
    if loses_guest:
        app.record(actor, "guest_removed", member=member["email"], trip_id=trip_id)
        tell(app, "guest_changed", trip, member["id"])
    settle(app, trip_id)
    return {"status": "going"}


