"""Who gets a free place, and when. These are the club's queue rules.

`settle_places` and `announce` can be run at any moment and any number of times:
they bring a trip up to date with the clock and its bookings. Every change to a
trip runs them, and so does the timer.

Before the late window: a free place goes to the first person waiting whose
party fits. If only pairs are waiting and one place is free, it is offered to
the first member of each pair in turn, to take alone, and held meanwhile.

In the late window: nothing is handed out. Everyone waiting is told each time a
place comes free, and the first to accept gets it.
"""


def size(booking):
    return 1 if booking["guest"] is None else 2


def waiting(ctx, trip_id):
    return ctx.all(
        "SELECT * FROM bookings WHERE trip_id = ? AND status = 'waiting' ORDER BY id", trip_id)


def booking(ctx, trip_id, member_id):
    return ctx.one(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def taken(ctx, trip_id):
    return ctx.one(
        "SELECT COALESCE(SUM(1 + (guest IS NOT NULL)), 0) FROM bookings "
        "WHERE trip_id = ? AND status = 'going'", trip_id)[0]


def free(ctx, trip):
    """Places nobody is in. Negative when the trip is over-full."""
    return trip["places"] - taken(ctx, trip["id"])


def unheld(ctx, trip):
    """Free places that are not being held for anyone."""
    return free(ctx, trip) - sum(1 for b in waiting(ctx, trip["id"]) if b["offer_until"])


def position(ctx, trip_id, member_id):
    return [b["member_id"] for b in waiting(ctx, trip_id)].index(member_id) + 1


def give_place(ctx, entry, with_guest=True):
    ctx.run(
        "UPDATE bookings SET status = 'going', offer_until = NULL, lapsed = 0, guest = ? "
        "WHERE id = ?", entry["guest"] if with_guest else None, entry["id"])
    ctx.drop_mail(entry["member_id"], entry["trip_id"],
                  ["waiting", "offer", "offer_withdrawn", "place_open"])


def _end_offer(ctx, entry, lapsed):
    ctx.run("UPDATE bookings SET offer_until = NULL, lapsed = ? WHERE id = ?",
            int(lapsed), entry["id"])
    ctx.drop_mail(entry["member_id"], entry["trip_id"], ["offer"])


def _promote_next(ctx, trip, quiet):
    """Gives a place to the first person waiting who fits, if there is one."""
    room = unheld(ctx, trip)
    for entry in waiting(ctx, trip["id"]):
        # A held place counts towards the party it is held for.
        if size(entry) - bool(entry["offer_until"]) <= room:
            give_place(ctx, entry)
            ctx.log("promoted", member=entry["member_id"], trip=trip["id"])
            if entry["member_id"] != quiet:
                ctx.mail("promoted", entry["member_id"], trip)
            return True
    return False


def settle_places(ctx, trip_id, quiet=None):
    """Ends old offers and moves people up. `quiet` is told by the caller."""
    trip = ctx.trip(trip_id)
    if trip["cancelled"] or ctx.started(trip):
        return
    if ctx.is_late(trip):
        ctx.run("UPDATE bookings SET offer_until = NULL, lapsed = 0 WHERE trip_id = ?", trip_id)
        ctx.drop_mail(trip_id=trip_id, kinds=["offer"])
        return
    ctx.run("UPDATE trips SET late_free = 0 WHERE id = ?", trip_id)
    ctx.drop_mail(trip_id=trip_id, kinds=["place_open"])

    for entry in waiting(ctx, trip_id):
        if entry["offer_until"] and entry["offer_until"] <= ctx.now:
            _end_offer(ctx, entry, lapsed=True)
            ctx.log("offer_lapsed", member=entry["member_id"], trip=trip_id)

    # Places were taken away: withdraw the newest offers first.
    held = sorted((b for b in waiting(ctx, trip_id) if b["offer_until"]),
                  key=lambda b: (b["offer_until"], b["id"]))
    while held and len(held) > max(free(ctx, trip), 0):
        entry = held.pop()
        _end_offer(ctx, entry, lapsed=False)
        ctx.log("offer_withdrawn", member=entry["member_id"], trip=trip_id)
        ctx.mail("offer_withdrawn", entry["member_id"], trip)

    while _promote_next(ctx, trip, quiet):
        pass
    if free(ctx, trip) <= 0:
        # The open place has gone, so the next one to free is new to everyone.
        ctx.run("UPDATE bookings SET lapsed = 0 WHERE trip_id = ?", trip_id)


def announce(ctx, trip_id):
    """Makes offers, tells the queue about late places and sends reminders."""
    trip = ctx.trip(trip_id)
    if trip["cancelled"] or ctx.started(trip):
        return
    if ctx.is_late(trip):
        _announce_late_places(ctx, trip)
    else:
        _make_offers(ctx, trip)
    _send_reminders(ctx, trip)


def _make_offers(ctx, trip):
    candidates = [b for b in waiting(ctx, trip["id"])
                  if size(b) > 1 and not b["offer_until"] and not b["lapsed"]]
    for entry in candidates[:max(unheld(ctx, trip), 0)]:
        until = ctx.now + ctx.config["claim_hours"] * 3600
        ctx.run("UPDATE bookings SET offer_until = ? WHERE id = ?", until, entry["id"])
        ctx.log("offered", member=entry["member_id"], trip=trip["id"])
        ctx.mail("offer", entry["member_id"], trip,
                 deadline=ctx.local(ctx.deadline(trip, until)), guest=entry["guest"])


def send_place_open(ctx, trip, entry):
    name = "place_open_without_guest" if size(entry) > free(ctx, trip) else "place_open"
    ctx.mail(name, entry["member_id"], trip, guest=entry["guest"] or "")


def _announce_late_places(ctx, trip):
    open_places = max(free(ctx, trip), 0)
    if open_places > trip["late_free"]:
        for entry in waiting(ctx, trip["id"]):
            send_place_open(ctx, trip, entry)
    elif not open_places:
        ctx.drop_mail(trip_id=trip["id"], kinds=["place_open"])
    ctx.run("UPDATE trips SET late_free = ? WHERE id = ?", open_places, trip["id"])


def _send_reminders(ctx, trip):
    if ctx.now < ctx.reminder_due(trip):
        return
    due = ctx.all(
        "SELECT b.member_id FROM bookings b WHERE b.trip_id = ? AND b.status = 'going' "
        "AND NOT EXISTS (SELECT 1 FROM reminders r WHERE r.trip_id = b.trip_id "
        "AND r.member_id = b.member_id AND r.time_version = ?) ORDER BY b.id",
        trip["id"], trip["time_version"])
    for row in due:
        ctx.run("INSERT INTO reminders VALUES (?, ?, ?)",
                trip["id"], row["member_id"], trip["time_version"])
        ctx.mail("reminder", row["member_id"], trip)


def alert_contacts(ctx, trip_id, what):
    """In the late window, asks the trip's organisers to phone people."""
    trip = ctx.trip(trip_id)
    if trip["cancelled"] or not ctx.is_late(trip):
        return
    count = max(free(ctx, trip), 0)
    free_text = "%d place%s free" % (count, " is" if count == 1 else "s are")
    names = [ctx.member(b["member_id"])["name"] for b in waiting(ctx, trip_id)]
    values = dict(what=what, free=free_text, waiting=", ".join(names) or "nobody")
    contacts = ctx.contacts(trip_id)
    for contact in contacts:
        ctx.mail("contacts_alert", contact["id"], trip, **values)
    if not contacts:
        ctx.mail("contacts_alert", trip=trip, address=ctx.club_contact(), **values)


def settle_all(ctx):
    for row in ctx.all(
            "SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ? ORDER BY starts_at",
            ctx.now):
        settle_places(ctx, row["id"])
        announce(ctx, row["id"])
