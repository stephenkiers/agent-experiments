"""The wording of every email."""

from datetime import datetime


def when(tx, seconds):
    """A time as members read it: club time zone, 24-hour clock."""
    local = datetime.fromtimestamp(seconds, tx.config.zone)
    return "%s %d %s %d at %s" % (
        local.strftime("%A"), local.day, local.strftime("%B"), local.year,
        local.strftime("%H:%M"),
    )


def _send(tx, to, subject, lines, kind, trip=None, expires_at=None):
    body = "\n\n".join(lines + [tx.config.club_name])
    tx.mail(
        to, "%s: %s" % (tx.config.club_name, subject), body, kind,
        trip_id=trip["id"] if trip else None, expires_at=expires_at,
    )


def _trip_line(tx, trip):
    return "%s, %s" % (trip["title"], when(tx, trip["starts_at"]))


def _with_guests(guests):
    return " (with %s)" % ", ".join(guests) if guests else ""


def _by(actor_is_member):
    return "" if actor_is_member else "An organiser has made this change for you."


def _about_trip(tx, member, trip, subject, text, kind, extra="", expires_at=None):
    lines = ["Hello %s," % member["name"], text, _trip_line(tx, trip)]
    if extra:
        lines.append(extra)
    _send(tx, member["email"], "%s - %s" % (subject, trip["title"]), lines, kind,
          trip, expires_at)


def login_link(tx, member, token, expires_at):
    _send(tx, member["email"], "your login link", [
        "Hello %s," % member["name"],
        "Use this link to log in. It works until %s." % when(tx, expires_at),
        "https://club.example/login?token=%s" % token,
    ], "login", expires_at=expires_at)


def booking_status(tx, member, trip, going, guests, position, can_accept, own, what):
    """Confirms where a booking stands after `what` was done to it."""
    if going:
        state = "You have a place%s." % _with_guests(guests)
    else:
        state = "You are number %d on the waiting list%s." % (position, _with_guests(guests))
    if can_accept:
        state += " There is room for you now: accept the place to take it."
    _about_trip(tx, member, trip, what, state, "booking", _by(own))


def dropped_out(tx, member, trip, own):
    _about_trip(tx, member, trip, "you have dropped out",
                "You are no longer signed up or waiting for this trip.", "dropout", _by(own))


def got_place(tx, member, trip, guests):
    _about_trip(tx, member, trip, "you have a place",
                "A place has come free and it is yours%s." % _with_guests(guests), "place")


def place_offer(tx, member, trip, free, guests):
    size = 1 + len(guests)
    text = ("%d place%s free. It is first come, first served: accept to take it."
            % (free, " is" if free == 1 else "s are"))
    extra = ""
    if size > free:
        extra = "Your booking needs %d places, so you cannot accept yet." % size
    _about_trip(tx, member, trip, "a place is free", text, "offer", extra,
                expires_at=trip["starts_at"])


def reminder(tx, member, trip, guests):
    _about_trip(tx, member, trip, "reminder",
                "A reminder that you have a place%s on this trip." % _with_guests(guests),
                "reminder", expires_at=trip["starts_at"])


def time_changed(tx, member, trip, old_starts_at):
    _about_trip(tx, member, trip, "new time",
                "The start of this trip has moved from %s. It is now:" % when(tx, old_starts_at),
                "change")


def cancelled(tx, member, trip):
    _about_trip(tx, member, trip, "cancelled", "This trip has been cancelled:", "cancelled")


def late_dropout(tx, address, trip, name, free):
    _send(tx, address, "late drop-out - %s" % trip["title"], [
        "%s is no longer coming on this trip:" % name,
        _trip_line(tx, trip),
        "Places free now: %d." % max(free, 0),
    ], "late-dropout", trip)


def empty_places(tx, address, trip, free, waiting):
    _send(tx, address, "places still empty - %s" % trip["title"], [
        "This trip still has empty places:",
        _trip_line(tx, trip),
        "Places free: %d of %d. Bookings on the waiting list: %d." % (free, trip["places"], waiting),
    ], "empty-place", trip, expires_at=trip["starts_at"])
