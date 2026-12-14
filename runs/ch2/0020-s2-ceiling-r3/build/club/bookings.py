"""Who gets a place. Every rule about places, waiting and offers is here.

A *booking* is one member plus their guests; a *place* is one seat.

While a trip is open (not cancelled, not started) there are two regimes:

* Early: a free place goes at once to the first waiting booking that fits it.
  If none fits (only members with guests are waiting), it is held for them one at
  a time, in order, for `claim_hours` each.
* Late (the last `late_window_hours`): nobody is moved up. Everyone waiting is
  told, and the first to accept gets it.

A waiting booking's `offered` column records what they have been told:
  NULL        nothing since the trip was last full
  'claim'     had a place held for them (still held if `offer_until` is set)
  'released'  a hold ended early through no fault of theirs; may be offered again
  'open'      told of a first-to-accept place
Everyone with a non-NULL value is told when the place has gone.
"""
import json
from datetime import datetime, time, timedelta

from .clock import parse, stored
from .errors import Refusal


def seats(booking):
    return 1 + len(json.loads(booking["guests"]))


def get_trip(conn, trip_id):
    trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise Refusal("We could not find that trip.", 404)
    return trip


def find(conn, trip_id, member_id):
    return conn.execute("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                        (trip_id, member_id)).fetchone()


def listed(conn, trip_id, status):
    """Bookings with their member's details, in the order they arrived."""
    return conn.execute(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b "
        "JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id", (trip_id, status)).fetchall()


def places_taken(conn, trip_id):
    return sum(seats(b) for b in listed(conn, trip_id, "going"))


def started(club, trip):
    return club.clock.now() >= parse(trip["starts_at"])


def is_open(club, trip):
    return not trip["cancelled"] and not started(club, trip)


def is_late(club, trip):
    window = timedelta(hours=club.config["late_window_hours"])
    return club.clock.now() >= parse(trip["starts_at"]) - window


def has_offer(club, trip, booking):
    if booking["status"] != "waiting" or not is_open(club, trip):
        return False
    if is_late(club, trip):
        return booking["offered"] == "open"
    until = booking["offer_until"]
    return until is not None and club.clock.now() < parse(until)


def state(club, conn, trip, member_id):
    """Where one member stands on one trip."""
    booking = find(conn, trip["id"], member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    ahead = conn.execute(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id < ?",
        (trip["id"], booking["id"])).fetchone()[0]
    return {"status": "waiting", "position": ahead + 1}


# ---- Mail about a trip ----

def contact_details(club, conn, trip_id):
    """Who replies go to: (addresses, names as written in the mail)."""
    rows = conn.execute(
        "SELECT m.email, m.name FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", (trip_id,)).fetchall()
    if rows:
        return [r["email"] for r in rows], " and ".join(r["name"] for r in rows)
    fallback = club.config["club_contact"]
    return ([fallback] if fallback else []), club.config["club_name"]


def notify(club, conn, trip, kind, to, name, **values):
    reply_to, contacts = contact_details(club, conn, trip["id"])
    club.mailer.queue(conn, kind, to, reply_to, name=name, contacts=contacts,
                      trip=trip["title"], when=club.clock.words(parse(trip["starts_at"])),
                      **values)


def guest_words(booking):
    names = json.loads(booking["guests"])
    return f" Your booking includes {' and '.join(names)}." if names else ""


# ---- Keeping a trip up to date ----

def _update(conn, booking, **changes):
    columns = ", ".join(f"{name} = ?" for name in changes)
    conn.execute(f"UPDATE bookings SET {columns} WHERE id = ?",
                 (*changes.values(), booking["id"]))


def _give_place(conn, booking, guests=None):
    changes = {"status": "going", "offered": None, "offer_until": None}
    if guests is not None:
        changes["guests"] = json.dumps(guests)
    _update(conn, booking, **changes)


def _place_taken(club, conn, trip):
    """Nothing is free: tell everyone who was offered a place that it has gone."""
    for b in listed(conn, trip["id"], "waiting"):
        if b["offered"]:
            _update(conn, b, offered=None, offer_until=None)
            notify(club, conn, trip, "place_taken", b["email"], b["name"])


def _settle_late(club, conn, trip, free):
    for b in listed(conn, trip["id"], "waiting"):
        if b["offered"] != "open":
            _update(conn, b, offered="open", offer_until=None)
            notify(club, conn, trip, "open_offer", b["email"], b["name"], free=free)


def _settle_early(club, conn, trip, quiet):
    now = club.clock.now()
    for b in listed(conn, trip["id"], "waiting"):
        if b["offer_until"] and now >= parse(b["offer_until"]):
            _update(conn, b, offer_until=None)  # unclaimed: they have had their turn

    while True:
        free = trip["places"] - places_taken(conn, trip["id"])
        if free <= 0:
            _place_taken(club, conn, trip)
            return
        waiting = listed(conn, trip["id"], "waiting")
        holder = next((b for b in waiting if b["offer_until"]), None)
        if holder:
            if seats(holder) > free:
                return  # the free places are held for them
            _update(conn, holder, offered="released", offer_until=None)
            continue
        fitting = next((b for b in waiting if seats(b) <= free), None)
        if fitting is None:
            break
        _give_place(conn, fitting)
        if fitting["member_id"] != quiet:
            notify(club, conn, trip, "promoted", fitting["email"], fitting["name"],
                   guests=guest_words(fitting))

    next_in_line = next((b for b in waiting if b["offered"] != "claim"), None)
    if next_in_line:
        until = now + timedelta(hours=club.config["claim_hours"])
        _update(conn, next_in_line, offered="claim", offer_until=stored(until))
        late_from = parse(trip["starts_at"]) - timedelta(hours=club.config["late_window_hours"])
        notify(club, conn, trip, "claim_offer", next_in_line["email"], next_in_line["name"],
               deadline=club.clock.words(min(until, late_from)))


def reminder_time(club, trip):
    local_day = parse(trip["starts_at"]).astimezone(club.config["zone"]).date()
    day = local_day - timedelta(days=club.config["reminder_days"])
    return datetime.combine(day, time(club.config["reminder_hour"]), club.config["zone"])


def _send_reminders(club, conn, trip):
    if club.clock.now() < reminder_time(club, trip):
        return
    for b in listed(conn, trip["id"], "going"):
        if b["reminded_for"] != trip["starts_at"]:
            _update(conn, b, reminded_for=trip["starts_at"])
            notify(club, conn, trip, "reminder", b["email"], b["name"], guests=guest_words(b))


def _alert_empty_places(club, conn, trip):
    alert_from = parse(trip["starts_at"]) - timedelta(
        hours=club.config["empty_place_alert_hours"])
    free = trip["places"] - places_taken(conn, trip["id"])
    if free <= 0 or trip["alerted_for"] == trip["starts_at"] or club.clock.now() < alert_from:
        return
    conn.execute("UPDATE trips SET alerted_for = ? WHERE id = ?",
                 (trip["starts_at"], trip["id"]))
    reply_to, _ = contact_details(club, conn, trip["id"])
    for address in reply_to:
        notify(club, conn, trip, "empty_place", address, "organiser", free=free)


def bring_up_to_date(club, conn, trip_id, quiet=None):
    """Apply everything now due on a trip. Safe to call at any time and often.

    `quiet` is a member whose own action is being handled, who therefore does not
    need mail saying they have got a place."""
    trip = get_trip(conn, trip_id)
    if not is_open(club, trip):
        return
    if is_late(club, trip):
        free = trip["places"] - places_taken(conn, trip_id)
        if free > 0:
            _settle_late(club, conn, trip, free)
        else:
            _place_taken(club, conn, trip)
    else:
        _settle_early(club, conn, trip, quiet)
    _send_reminders(club, conn, trip)
    _alert_empty_places(club, conn, trip)


# ---- What members (or organisers for them) do ----

def _require_open(club, trip):
    if trip["cancelled"]:
        raise Refusal("Sorry, this trip has been cancelled.", 409)
    if started(club, trip):
        raise Refusal("Sorry, this trip has already started.", 409)


def sign_up(club, conn, trip_id, member, guest_name=None):
    """Join a trip, or add a guest to a booking. Returns what changed:
    "joined", "guest" or None (a repeat click)."""
    bring_up_to_date(club, conn, trip_id)
    trip = get_trip(conn, trip_id)
    _require_open(club, trip)
    booking = find(conn, trip_id, member["id"])
    guests = json.loads(booking["guests"]) if booking else []
    new_guest = guest_name and guest_name.casefold() not in (g.casefold() for g in guests)
    if booking and not new_guest:
        return None

    limit = club.config["guest_limit"]
    if new_guest:
        if len(guests) >= limit:
            if limit == 0:
                raise Refusal("Sorry, guests cannot come on trips.", 409)
            allowed = "one guest" if limit == 1 else f"{limit} guests"
            raise Refusal(f"You can only bring {allowed} on a trip.", 409)
        guests = guests + [guest_name]

    waiting = listed(conn, trip_id, "waiting")
    free = trip["places"] - places_taken(conn, trip_id)
    if booking:
        held = any(has_offer(club, trip, b) and b["id"] != booking["id"] for b in waiting)
        queue_jump = booking["status"] == "going" and held
        if free < 1 or queue_jump:
            raise Refusal("The trip is full, so a guest cannot be added.", 409)
        _update(conn, booking, guests=json.dumps(guests))
    else:
        conn.execute("INSERT INTO bookings (trip_id, member_id, status, guests) "
                     "VALUES (?, ?, 'waiting', ?)", (trip_id, member["id"], json.dumps(guests)))
        # Early on, settling below gives them a place if they are due one. Late on
        # nobody is moved up, but with no queue ahead they can simply have it.
        if is_late(club, trip) and not waiting and 1 + len(guests) <= free:
            _give_place(conn, find(conn, trip_id, member["id"]))
    bring_up_to_date(club, conn, trip_id, quiet=member["id"])
    return "guest" if booking else "joined"


def drop_out(club, conn, trip_id, member):
    """Leave a trip. Returns False if they were not on it."""
    bring_up_to_date(club, conn, trip_id)
    trip = get_trip(conn, trip_id)
    if started(club, trip):
        raise Refusal("Sorry, it is too late because this trip has already started.", 409)
    booking = find(conn, trip_id, member["id"])
    if booking is None:
        return False
    _require_open(club, trip)
    conn.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
    bring_up_to_date(club, conn, trip_id)
    return True


def accept(club, conn, trip_id, member):
    """Take an offered place. Returns False if they already have one."""
    bring_up_to_date(club, conn, trip_id)
    trip = get_trip(conn, trip_id)
    _require_open(club, trip)
    booking = find(conn, trip_id, member["id"])
    if booking and booking["status"] == "going":
        return False
    free = trip["places"] - places_taken(conn, trip_id)
    if not booking or free < 1 or not has_offer(club, trip, booking):
        raise Refusal("Sorry, that place has gone and is no longer on offer.", 409)
    # With fewer places than the booking needs, guests are left behind.
    _give_place(conn, booking, json.loads(booking["guests"])[:free - 1])
    bring_up_to_date(club, conn, trip_id, quiet=member["id"])
    return True
