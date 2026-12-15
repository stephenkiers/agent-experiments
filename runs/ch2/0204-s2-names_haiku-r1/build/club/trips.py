"""Trips: places, the waiting list, offers, guests and reminders.

The rules, in one place:

- A trip has `places` seats. A booking takes 1 seat, or 2 with a guest.
- A full trip takes the sign-up onto the waiting list, in order of joining.
- A freed seat goes to the first waiting booking that fits in it. A single
  person may be passed over for a member-plus-guest booking that doesn't fit;
  that booking keeps its place in line.
- If only member-plus-guest bookings are waiting and one seat is free, the seat
  is offered to them in order, one at a time. An offer holds the seat for
  `claim_hours`. Accepting takes the place without the guest. An unclaimed offer
  passes to the next in line.
- In the last `late_window_hours` before the start, nothing is handed out
  automatically. Everyone waiting is emailed, and the first to accept gets it.
- Each member gets one reminder per start time, `reminder_days` before the trip
  at `reminder_hour` in club time. A member who gets a place after that time is
  reminded straight away.

Bookings are stored with a status: "going", "waiting" or "offered". The
waiting list is every booking that is not going, in `seq` order.
"""

from datetime import datetime, timedelta

from .errors import ApiError
from .fields import places, text, when
from .history import audit
from .mail import club_contact_list, queue, trip_reply_to
from .people import contact_members, get_member, is_organiser, public_name, require_member
from .timeutil import UTC, fmt_club, fmt_utc, parse_utc


# ---------------------------------------------------------------- lookups

def require_trip(state, trip_id):
    trip = state["trips"].get(str(trip_id))
    if trip is None:
        raise ApiError(404, "There's no trip with that number.")
    return trip


def starts(trip):
    return parse_utc(trip["starts_at"])


def has_started(ctx, trip):
    return ctx.now >= starts(trip)


def is_open(ctx, trip):
    """Not cancelled and not yet started: the only time places can change hands."""
    return not trip["cancelled"] and not has_started(ctx, trip)


def in_late_window(ctx, trip):
    return is_open(ctx, trip) and ctx.now >= starts(trip) - timedelta(
        hours=ctx.settings["late_window_hours"]
    )


def seats(booking):
    return 2 if booking["guest_name"] else 1


def find_booking(trip, member_id):
    return next((b for b in trip["bookings"] if b["member_id"] == member_id), None)


def _in_order(bookings):
    return sorted(bookings, key=lambda b: b["seq"])


def going_of(trip):
    return _in_order(b for b in trip["bookings"] if b["status"] == "going")


def waiting_of(trip):
    return _in_order(b for b in trip["bookings"] if b["status"] == "waiting")


def queue_of(trip):
    """Everyone not going, in line order: waiting and offered."""
    return _in_order(b for b in trip["bookings"] if b["status"] != "going")


def seats_taken(trip):
    return sum(seats(b) for b in going_of(trip))


def holds(trip):
    """Seats held by offers. Each offer holds one seat."""
    return sum(1 for b in trip["bookings"] if b["status"] == "offered")


def free_seats(trip):
    return trip["places"] - seats_taken(trip) - holds(trip)


def position_of(trip, booking):
    return [b["seq"] for b in queue_of(trip)].index(booking["seq"]) + 1


def _next_seq(trip):
    seq = trip["next_seq"]
    trip["next_seq"] = seq + 1
    return seq


def _drop(trip, booking):
    trip["bookings"] = [b for b in trip["bookings"] if b["seq"] != booking["seq"]]


def _offer_expired(ctx, booking):
    return parse_utc(booking["offer_expires_at"]) <= ctx.now


# ---------------------------------------------------------------- mail

def _trip_values(ctx, trip):
    return {
        "trip_title": trip["title"],
        "trip_time": fmt_club(starts(trip), ctx.tz),
        "description": trip["description"],
        "link": f"{ctx.settings['site_url']}/trips/{trip['id']}",
    }


def _mail_member(ctx, state, trip, member, kind, **extra):
    values = {**_trip_values(ctx, trip), "member_name": member["name"], **extra}
    queue(ctx, state, kind, member["email"], values, trip_reply_to(state, trip, ctx.settings))


def _mail_organisers(ctx, state, trip, member, kind):
    """Mail to the trip's contacts, for when a place is given up close to the start."""
    recipients = [m["email"] for m in contact_members(state, trip)] or club_contact_list(ctx.settings)
    values = {**_trip_values(ctx, trip), "member_name": member["name"]}
    for email in recipients:
        queue(ctx, state, kind, email, values, recipients)


def _members_of(state, bookings):
    for booking in bookings:
        member = get_member(state, booking["member_id"])
        if member is not None:
            yield member


# ---------------------------------------------------------------- views

def trip_view(ctx, state, trip, viewer, detailed=False):
    """The trip as one member sees it. Organisers also get waiting_count; with `detailed`, the full lists."""
    booking = find_booking(trip, viewer["id"])
    view = {
        "id": trip["id"],
        "title": trip["title"],
        "description": trip["description"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": seats_taken(trip),
        "cancelled": trip["cancelled"],
        "cancel_reason": trip["cancel_reason"],
        "contacts": [{"member_id": m["id"], "name": m["name"]} for m in contact_members(state, trip)],
        "me": _me(ctx, trip, booking),
    }
    if viewer["organiser"]:
        view["waiting_count"] = sum(seats(b) for b in queue_of(trip))
        if detailed:
            view["going"] = [_organiser_entry(state, b) for b in going_of(trip)]
            view["waiting"] = [_organiser_entry(state, b, with_offer=True) for b in queue_of(trip)]
            return view
    if booking is not None and booking["status"] == "going":
        view["going"] = [_member_entry(state, b) for b in going_of(trip)]
    return view


def _me(ctx, trip, booking):
    if booking is None:
        return {"status": "none", "position": None, "guest_name": None, "offer_expires_at": None, "can_accept": False}
    status = booking["status"]
    can_accept = False
    if is_open(ctx, trip):
        if status == "offered":
            can_accept = not _offer_expired(ctx, booking)
        elif status == "waiting":
            can_accept = in_late_window(ctx, trip) and free_seats(trip) >= 1
    return {
        "status": status,
        "position": position_of(trip, booking) if status == "waiting" else None,
        "guest_name": booking["guest_name"],
        "offer_expires_at": booking["offer_expires_at"] if status == "offered" else None,
        "can_accept": can_accept,
    }


def _member_entry(state, booking):
    """What a member with a place sees of someone going: 'Mary O.', with ' + guest' if they bring one."""
    member = get_member(state, booking["member_id"])
    name = public_name(member) if member else "Former member"
    return {"name": f"{name} + guest" if booking["guest_name"] else name}


def _organiser_entry(state, booking, with_offer=False):
    member = get_member(state, booking["member_id"])
    entry = {
        "member_id": booking["member_id"],
        "name": member["name"] if member else "Former member",
        "phone": member["phone"] if member else "",
        "guest_name": booking["guest_name"],
    }
    if with_offer:
        entry["offer_expires_at"] = booking["offer_expires_at"]
    return entry


# ---------------------------------------------------------------- organisers' trip changes

def create_trip(ctx, state, actor, body):
    title = text(body.get("title"), "title", 200, required=True)
    starts_at = when(body.get("starts_at"))
    if starts_at <= ctx.now:
        raise ApiError(400, "A trip can't be set in the past. Please choose a later start time.")
    seats_wanted = places(body.get("places"))
    description = text(body.get("description"), "description", 5000)

    state["counters"]["trip"] += 1
    trip = {
        "id": state["counters"]["trip"],
        "title": title,
        "description": description,
        "starts_at": fmt_utc(starts_at),
        "places": seats_wanted,
        "cancelled": False,
        "cancel_reason": "",
        "contacts": [actor["id"]],
        "bookings": [],
        "next_seq": 1,
        "reminded": {},  # member id -> the starts_at they were last reminded for
    }
    state["trips"][str(trip["id"])] = trip
    audit(state, ctx, "trip_create", trip_id=trip["id"], by=actor)
    return trip


def _contacts(state, value):
    if not isinstance(value, list):
        raise ApiError(400, "Contacts must be a list of organisers' member numbers.")
    ids = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            raise ApiError(400, "Contacts must be a list of organisers' member numbers.")
        if not is_organiser(get_member(state, item)):
            raise ApiError(400, "Only current organisers can be trip contacts.")
        if item not in ids:
            ids.append(item)
    return ids


def update_trip(ctx, state, actor, trip, body):
    if trip["cancelled"]:
        raise ApiError(409, "This trip has been cancelled, so it can't be changed.")
    if has_started(ctx, trip) and any(k in body for k in ("title", "starts_at", "places")):
        raise ApiError(409, "This trip has already started, so its date, places and title can't be changed.")

    changes = {}
    if "title" in body:
        changes["title"] = text(body["title"], "title", 200, required=True)
    if "description" in body:
        changes["description"] = text(body["description"], "description", 5000)
    if "starts_at" in body:
        new_start = when(body["starts_at"])
        if new_start <= ctx.now:
            raise ApiError(400, "A trip can't be moved into the past.")
        changes["starts_at"] = fmt_utc(new_start)
    if "places" in body:
        changes["places"] = places(body["places"])
    if "contacts" in body:
        changes["contacts"] = _contacts(state, body["contacts"])

    timing_changed = "starts_at" in changes and changes["starts_at"] != trip["starts_at"]
    places_changed = "places" in changes and changes["places"] != trip["places"]
    trip.update(changes)
    audit(state, ctx, "trip_update", trip_id=trip["id"], by=actor)
    if timing_changed:
        for member in _members_of(state, trip["bookings"]):
            _mail_member(ctx, state, trip, member, "trip_changed")
    if timing_changed or places_changed:
        settle(ctx, state, trip)  # a new date moves reminders; more places may free seats
    return trip_view(ctx, state, trip, actor, detailed=True)


def cancel_trip(ctx, state, actor, trip, body):
    if trip["cancelled"]:
        raise ApiError(409, "This trip has already been cancelled.")
    if has_started(ctx, trip):
        raise ApiError(409, "This trip has already started, so it can't be cancelled.")
    reason = text(body.get("reason"), "reason", 500)
    trip["cancelled"] = True
    trip["cancel_reason"] = reason
    audit(state, ctx, "trip_cancel", trip_id=trip["id"], by=actor)
    for member in _members_of(state, trip["bookings"]):
        _mail_member(ctx, state, trip, member, "trip_cancelled", reason=reason)
    return trip_view(ctx, state, trip, actor, detailed=True)


def list_trips(ctx, state, viewer, include_past):
    trips = sorted(state["trips"].values(), key=lambda t: t["starts_at"])
    if not include_past:
        trips = [t for t in trips if not has_started(ctx, t)]
    return [trip_view(ctx, state, t, viewer) for t in trips]


def get_trip(ctx, state, viewer, trip):
    return trip_view(ctx, state, trip, viewer, detailed=True)


# ---------------------------------------------------------------- signing up, dropping out

def _target(state, actor, body):
    """The member an action is for: the one logged in, or, for an organiser, the member_id sent."""
    member_id = body.get("member_id")
    if member_id is None or member_id == actor["id"]:
        return actor
    if not actor["organiser"]:
        raise ApiError(403, "Only organisers can do that for another member.")
    if isinstance(member_id, bool) or not isinstance(member_id, int):
        raise ApiError(400, "'member_id' must be a member's number.")
    member = require_member(state, member_id)
    if not member["active"]:
        raise ApiError(409, "That member has been switched off.")
    return member


def _require_open(ctx, trip):
    if trip["cancelled"]:
        raise ApiError(409, "This trip has been cancelled.")
    if has_started(ctx, trip):
        raise ApiError(409, "This trip has already started, so places can no longer be booked or given up.")


def _guest(body):
    value = body.get("guest_name")
    if value is None:
        return None
    if not isinstance(value, str):
        raise ApiError(400, "The guest's name must be text.")
    value = value.strip()
    if not value:
        return None
    if len(value) > 100:
        raise ApiError(400, "The guest's name is too long; please keep it to 100 characters.")
    return value


def _status(trip, member_id):
    booking = find_booking(trip, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "waiting":
        return {"status": "waiting", "position": position_of(trip, booking)}
    return {"status": booking["status"]}


def signup(ctx, state, actor, trip, body):
    member = _target(state, actor, body)
    _require_open(ctx, trip)
    guest = _guest(body)
    booking = find_booking(trip, member["id"])
    if booking is None:
        return _join(ctx, state, actor, trip, member, guest)

    if guest and booking["guest_name"] is None:
        # A guest can only be added to a place already held. Refused, the booking stays as it was.
        if booking["status"] != "going":
            raise ApiError(409, "A guest can only be added once you have a place on the trip.")
        if free_seats(trip) < 1:
            raise ApiError(409, "There isn't room for your guest, so your booking stays as it was.")
        booking["guest_name"] = guest
        audit(state, ctx, "guest_add", member=member, trip_id=trip["id"], by=actor)
        _mail_member(ctx, state, trip, member, "guest_changed", guest_name=guest)
    return _status(trip, member["id"])


def _join(ctx, state, actor, trip, member, guest):
    booking = {
        "member_id": member["id"],
        "guest_name": guest,
        "status": "waiting",
        "seq": _next_seq(trip),
        "offer_expires_at": None,
    }
    trip["bookings"].append(booking)
    someone_ahead = any(b["seq"] != booking["seq"] for b in queue_of(trip))
    if not someone_ahead and free_seats(trip) >= seats(booking):
        booking["status"] = "going"
    audit(state, ctx, "signup", member=member, trip_id=trip["id"], by=actor)
    # Silent: the member is told below how things stand for them, so no separate 'promoted' email.
    settle(ctx, state, trip, silent=frozenset({member["id"]}))

    if booking["status"] == "going":
        _mail_member(ctx, state, trip, member, "signed_up")
    elif booking["status"] == "waiting":
        _mail_member(ctx, state, trip, member, "waitlisted", position=position_of(trip, booking))
    return _status(trip, member["id"])


def dropout(ctx, state, actor, trip, body):
    member = _target(state, actor, body)
    _require_open(ctx, trip)
    booking = find_booking(trip, member["id"])
    if booking is None:
        return {"status": "none"}
    was_going = booking["status"] == "going"
    _drop(trip, booking)
    audit(state, ctx, "dropout", member=member, trip_id=trip["id"], by=actor)
    _mail_member(ctx, state, trip, member, "dropped_out")
    if was_going and in_late_window(ctx, trip):
        _mail_organisers(ctx, state, trip, member, "late_dropout")
    settle(ctx, state, trip)
    return {"status": "none"}


def remove_guest(ctx, state, actor, trip, body):
    member = _target(state, actor, body)
    _require_open(ctx, trip)
    booking = find_booking(trip, member["id"])
    if booking is None or booking["guest_name"] is None:
        return _status(trip, member["id"])
    was_going = booking["status"] == "going"
    booking["guest_name"] = None
    audit(state, ctx, "guest_remove", member=member, trip_id=trip["id"], by=actor)
    _mail_member(ctx, state, trip, member, "guest_changed", guest_name="none")
    if was_going and in_late_window(ctx, trip):
        _mail_organisers(ctx, state, trip, member, "late_dropout")
    settle(ctx, state, trip)
    return _status(trip, member["id"])


def accept(ctx, state, actor, trip):
    """Take a place that is offered to you, or (close to the start) one that is free."""
    _require_open(ctx, trip)
    booking = find_booking(trip, actor["id"])
    if booking is None:
        raise ApiError(409, "You aren't on the waiting list for this trip.")
    if booking["status"] == "going":
        return {"status": "going"}

    if booking["status"] == "offered":
        if _offer_expired(ctx, booking):
            # Refused without changing anything; the background job moves the offer on.
            raise ApiError(409, "Your offer ran out before you accepted it.")
        own_hold = 1
    else:
        if not in_late_window(ctx, trip):
            raise ApiError(409, "No place is being offered to you right now.")
        own_hold = 0

    available = trip["places"] - seats_taken(trip) - (holds(trip) - own_hold)
    dropped_guest = False
    if seats(booking) > available:
        if booking["guest_name"] and available >= 1:
            booking["guest_name"] = None  # the place is for the member alone
            dropped_guest = True
        else:
            raise ApiError(409, "There isn't a free place for you at the moment.")
    _give_place(ctx, state, trip, booking, by=actor, notify=True)
    if dropped_guest:
        settle(ctx, state, trip)  # the guest's seat is free now
    else:
        remind(ctx, state, trip)
    return {"status": "going"}


def release_member_places(ctx, state, member):
    """Take a member off every trip that is still open, and pass their places on."""
    for trip in state["trips"].values():
        if not is_open(ctx, trip):
            continue
        booking = find_booking(trip, member["id"])
        if booking is not None:
            _drop(trip, booking)
            settle(ctx, state, trip)


# ---------------------------------------------------------------- giving out places

def _give_place(ctx, state, trip, booking, by, notify):
    """Make a waiting or offered booking a place. `by` is None when the system does it."""
    booking["status"] = "going"
    booking["offer_expires_at"] = None
    member = get_member(state, booking["member_id"])
    audit(state, ctx, "accept", member=member, trip_id=trip["id"], by=by)
    if notify and member is not None:
        _mail_member(ctx, state, trip, member, "promoted")


def _offer(ctx, state, trip, booking):
    expires = ctx.now + timedelta(hours=ctx.settings["claim_hours"])
    booking["status"] = "offered"
    booking["offer_expires_at"] = fmt_utc(expires)
    member = get_member(state, booking["member_id"])
    if member is not None:
        _mail_member(ctx, state, trip, member, "offer", deadline=fmt_club(expires, ctx.tz))


def _rotate(bookings, after_seq):
    """Put the bookings after `after_seq` first, then the rest, so an expired offer passes on."""
    if after_seq is None:
        return bookings
    later = [b for b in bookings if b["seq"] > after_seq]
    earlier = [b for b in bookings if b["seq"] <= after_seq]
    return later + earlier


def allocate(ctx, state, trip, after_seq=None, silent=frozenset()):
    """Hand out any free places, by the rules at the top of this file."""
    if not is_open(ctx, trip):
        return
    if in_late_window(ctx, trip):
        if free_seats(trip) >= 1:
            for member in _members_of(state, waiting_of(trip)):
                _mail_member(ctx, state, trip, member, "place_free")
        return

    while free_seats(trip) >= 1:
        free = free_seats(trip)
        candidate = next((b for b in waiting_of(trip) if seats(b) <= free), None)
        if candidate is None:
            break
        _give_place(ctx, state, trip, candidate, by=None, notify=candidate["member_id"] not in silent)

    while free_seats(trip) >= 1:
        ordered = _rotate(waiting_of(trip), after_seq)
        if not ordered:
            break
        _offer(ctx, state, trip, ordered[0])
        after_seq = None


def expire_offers(ctx, state, trip):
    """Offers that ran out pass to the next in line."""
    if not is_open(ctx, trip):
        return
    expired = [b for b in queue_of(trip) if b["status"] == "offered" and _offer_expired(ctx, b)]
    for booking in expired:
        booking["status"] = "waiting"
        booking["offer_expires_at"] = None
        settle(ctx, state, trip, after_seq=booking["seq"])


def settle(ctx, state, trip, after_seq=None, silent=frozenset()):
    """Run after anything that changes a trip's places or bookings."""
    allocate(ctx, state, trip, after_seq=after_seq, silent=silent)
    remind(ctx, state, trip)


# ---------------------------------------------------------------- reminders

def reminder_due(ctx, trip):
    """When the reminder is due: `reminder_days` before the trip's date, at `reminder_hour` club time."""
    local_start = starts(trip).astimezone(ctx.tz)
    day = local_start.date() - timedelta(days=ctx.settings["reminder_days"])
    due = datetime(day.year, day.month, day.day, ctx.settings["reminder_hour"], tzinfo=ctx.tz)
    return due.astimezone(UTC)


def remind(ctx, state, trip):
    """Send each member with a place their reminder, once per start time."""
    if not is_open(ctx, trip) or ctx.now < reminder_due(ctx, trip):
        return
    for booking in going_of(trip):
        key = str(booking["member_id"])
        if trip["reminded"].get(key) == trip["starts_at"]:
            continue
        member = get_member(state, booking["member_id"])
        if member is None:
            continue
        trip["reminded"][key] = trip["starts_at"]
        _mail_member(ctx, state, trip, member, "reminder")
