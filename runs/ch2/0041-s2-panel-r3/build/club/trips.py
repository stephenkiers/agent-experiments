"""Trips, bookings, the waiting list and reminders: the club's rules live here."""
import json

from .clock import iso
from .errors import Refused
from .fields import moment, text, whole_number

# ---------------------------------------------------------------- reading

def get(unit, trip_id):
    row = unit.one("SELECT * FROM trips WHERE id=?", trip_id)
    if row is None:
        raise Refused("no such trip", 404)
    return row


def _bookings(unit, trip_id, status):
    """People on a trip with this status, in the order they joined."""
    rows = unit.all(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b JOIN members m ON m.id=b.member_id"
        " WHERE b.trip_id=? AND b.status=? ORDER BY b.queue_seq", trip_id, status)
    return [dict(row, guests=json.loads(row["guests"])) for row in rows]


def _booking(unit, trip_id, member_id):
    """The member's current booking (going or waiting), or None."""
    row = unit.one("SELECT * FROM bookings WHERE trip_id=? AND member_id=?"
                   " AND status<>'dropped'", trip_id, member_id)
    return row and dict(row, guests=json.loads(row["guests"]))


def _size(booking):
    return 1 + len(booking["guests"])


def _free(unit, trip):
    """Places left. Negative if an organiser has cut places below the number going."""
    return trip["places"] - sum(map(_size, _bookings(unit, trip["id"], "going")))


def _in_late_window(unit, trip):
    return trip["starts_at"] - unit.settings.late_window_hours * 3600 <= unit.now


def _held_for_waiting(unit, trip, member_id):
    """Late on, a free place is offered to the waiting list, so others can't walk in."""
    free = _free(unit, trip)
    return _in_late_window(unit, trip) and any(
        _size(b) <= free and b["member_id"] != member_id
        for b in _bookings(unit, trip["id"], "waiting"))


def _status(unit, trip_id, member_id):
    booking = _booking(unit, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    queue = [b["member_id"] for b in _bookings(unit, trip_id, "waiting")]
    return {"status": "waiting", "position": queue.index(member_id) + 1}


def _short_name(name):
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def view(unit, trip, detail=False):
    """A trip as the person asking is allowed to see it."""
    going = _bookings(unit, trip["id"], "going")
    mine = _booking(unit, trip["id"], unit.actor["id"])
    result = {
        "id": trip["id"], "title": trip["title"], "starts_at": iso(trip["starts_at"]),
        "starts_at_local": unit.settings.local(trip["starts_at"]).strftime("%Y-%m-%d %H:%M"),
        "places": trip["places"], "places_taken": sum(map(_size, going)),
        "description": trip["description"], "meeting_point": trip["meeting_point"],
        "cancelled": bool(trip["cancelled"]), "cancel_reason": trip["cancel_reason"],
        "contacts": [row["member_id"] for row in unit.all(
            "SELECT member_id FROM contacts WHERE trip_id=? ORDER BY member_id", trip["id"])],
        "you": dict(_status(unit, trip["id"], unit.actor["id"]),
                    guests=mine["guests"] if mine else []),
    }
    if not detail:
        return result
    if unit.actor["organiser"]:
        for key, people in (("going", going),
                            ("waiting", _bookings(unit, trip["id"], "waiting"))):
            result[key] = [{"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                            "guests": b["guests"],
                            "guest_name": ", ".join(b["guests"]) or None} for b in people]
    elif mine and mine["status"] == "going":
        # Short names only: no surnames, phone numbers or guests' names.
        result["going"] = [{"name": _short_name(b["name"]), "plus_guests": len(b["guests"])}
                           for b in going if b["member_id"] != unit.actor["id"]]
    return result


def listing(unit, include_past):
    rows = unit.all("SELECT * FROM trips WHERE starts_at>? OR ? ORDER BY starts_at, id",
                    unit.now, include_past)
    return [view(unit, row) for row in rows]

# ---------------------------------------------------------------- mail

def _reply_to(unit, trip_id):
    rows = unit.all("SELECT m.email FROM contacts c JOIN members m ON m.id=c.member_id"
                    " WHERE c.trip_id=? AND m.active=1 AND m.organiser=1 ORDER BY m.id", trip_id)
    return [row["email"] for row in rows] or [unit.settings.club_contact]


def _tell(unit, kind, trip, member_id, **extra):
    """Email one person about a trip."""
    member = unit.one("SELECT * FROM members WHERE id=? AND active=1", member_id)
    if member is None:
        return
    start = unit.settings.local(trip["starts_at"])
    booking = _booking(unit, trip["id"], member_id)
    guests = booking["guests"] if booking else []
    by_other = unit.actor and unit.actor["id"] != member_id
    values = {
        "name": member["name"], "title": trip["title"],
        "date": f"{start:%A} {start.day} {start:%B %Y}", "time": f"{start:%H:%M}",
        "meeting_point": trip["meeting_point"] or "to be confirmed",
        "description": trip["description"],
        "guest_note": f"Your guest: {', '.join(guests)}." if guests else "",
        "by_note": f"{unit.actor['name']} (organiser) did this for you." if by_other else "",
        "link": f"{unit.settings.site_url.rstrip('/')}/trips/{trip['id']}",
    }
    values.update(extra)
    unit.mail(kind, member["email"], values, reply_to=_reply_to(unit, trip["id"]),
              trip_id=trip["id"], member_id=member_id)


def _tell_contacts(unit, trip, news):
    """Alert the trip's organisers to late news that may need a phone call."""
    waiting = ", ".join(b["name"] for b in _bookings(unit, trip["id"], "waiting")) or "nobody"
    for row in unit.all("SELECT member_id FROM contacts WHERE trip_id=?", trip["id"]):
        if not unit.actor or row["member_id"] != unit.actor["id"]:
            _tell(unit, "organiser_notice", trip, row["member_id"], news=news,
                  waiting_names=waiting, free=max(_free(unit, trip), 0), by_note="")


def _cancel_pending(unit, trip_id, member_id=None):
    """Drop unsent reminders and offers that no longer apply."""
    who, args = (" AND member_id=?", [member_id]) if member_id else ("", [])
    rows = unit.all("SELECT id, kind, member_id FROM mail WHERE trip_id=? AND status='pending'"
                    " AND kind IN ('reminder','place_free')" + who, trip_id, *args)
    for row in rows:
        unit.run("UPDATE mail SET status='cancelled' WHERE id=?", row["id"])
        if row["kind"] == "reminder":  # never sent, so it is still owed
            unit.run("DELETE FROM reminders WHERE trip_id=? AND member_id=?",
                     trip_id, row["member_id"])

# ---------------------------------------------------------------- waiting list and reminders

def settle(unit, trip_id, freed=False):
    """Bring a trip up to date after a change, or as time passes.

    Before the late window, waiting people who fit are moved up in order; a
    party too big for the space is passed over but keeps its turn. Inside the
    window nobody is moved: if places have just been `freed`, everyone waiting
    is told and the first to accept gets one. Then any due reminders are queued.
    """
    trip = get(unit, trip_id)
    if trip["cancelled"] or trip["starts_at"] <= unit.now:
        return
    if not _in_late_window(unit, trip):
        for booking in _bookings(unit, trip_id, "waiting"):
            if _size(booking) <= _free(unit, trip):
                _promote(unit, trip, booking["member_id"], automatic=True)
    elif freed and _free(unit, trip) > 0:
        for booking in _bookings(unit, trip_id, "waiting"):
            need = (f"You are waiting with a guest, so you need {_size(booking)} places."
                    if booking["guests"] else "")
            _tell(unit, "place_free", trip, booking["member_id"],
                  free=_free(unit, trip), need_note=need, by_note="")
    _remind(unit, trip)


def settle_all(unit):
    for row in unit.all("SELECT id FROM trips WHERE cancelled=0 AND starts_at>?", unit.now):
        settle(unit, row["id"])


def _promote(unit, trip, member_id, automatic):
    unit.run("UPDATE bookings SET status='going' WHERE trip_id=? AND member_id=?",
             trip["id"], member_id)
    unit.record("promoted" if automatic else "accepted", trip["id"], member_id,
                system=automatic)
    _tell(unit, "promoted", trip, member_id, **({"by_note": ""} if automatic else {}))


def _remind(unit, trip):
    """Queue reminders that are due and not yet queued. The record makes it happen once."""
    if unit.now < unit.settings.reminder_time(trip["starts_at"]):
        return
    for booking in _bookings(unit, trip["id"], "going"):
        added = unit.run("INSERT OR IGNORE INTO reminders VALUES (?,?,?)",
                         trip["id"], booking["member_id"], trip["time_version"]).rowcount
        if added:
            _tell(unit, "reminder", trip, booking["member_id"], by_note="")

# ---------------------------------------------------------------- what members do

def _open_trip(unit, trip_id):
    trip = get(unit, trip_id)
    if trip["cancelled"]:
        raise Refused("this trip has been cancelled")
    if trip["starts_at"] <= unit.now:
        raise Refused("this trip has already started")
    settle(unit, trip_id)  # anyone already due a place gets it before newcomers
    return trip


def _subject_of(unit, body):
    """The member being booked: yourself, or anyone if you are an organiser."""
    member_id = body.get("member_id")
    if member_id is None:
        return unit.actor["id"]
    whole_number(member_id, "member_id")
    if member_id == unit.actor["id"]:
        return member_id
    if not unit.actor["organiser"]:
        raise Refused("only an organiser can do that for someone else", 403)
    if not unit.one("SELECT 1 FROM members WHERE id=? AND active=1", member_id):
        raise Refused("no such member", 404)
    return member_id


def sign_up(unit, trip_id, body):
    trip = _open_trip(unit, trip_id)
    member_id = _subject_of(unit, body)
    guest = text(body, "guest_name", limit=100)
    booking = _booking(unit, trip_id, member_id)
    guests = booking["guests"] if booking else []
    if booking and (not guest or guest in guests):
        return _status(unit, trip_id, member_id)  # asking twice changes nothing
    if guest:
        limit = unit.settings.max_guests
        if len(guests) >= limit:
            raise Refused(f"each member can bring at most {limit} guest(s)")
        guests = guests + [guest]

    if booking:  # adding a guest to an existing booking
        if _free(unit, trip) < 1 or (booking["status"] == "going"
                                     and _held_for_waiting(unit, trip, member_id)):
            raise Refused("there is no place for a guest; your own booking is unchanged")
        status = booking["status"]
        unit.run("UPDATE bookings SET guests=? WHERE trip_id=? AND member_id=?",
                 json.dumps(guests), trip_id, member_id)
        unit.record("guest_added", trip_id, member_id, guest=guest)
    else:
        fits = 1 + len(guests) <= _free(unit, trip)
        status = "going" if fits and not _held_for_waiting(unit, trip, member_id) else "waiting"
        unit.run("INSERT OR REPLACE INTO bookings VALUES (?,?,?,?,"
                 " (SELECT COALESCE(MAX(queue_seq),0)+1 FROM bookings))",
                 trip_id, member_id, status, json.dumps(guests))
        unit.record("signed_up", trip_id, member_id, status=status, guests=guests)

    result = _status(unit, trip_id, member_id)
    if status == "going":
        _tell(unit, "signup", trip, member_id)
    else:
        offer = ""
        if _in_late_window(unit, trip) and _free(unit, trip) >= 1 + len(guests):
            offer = "A place is free now: the first person waiting to accept it gets it."
        _tell(unit, "waiting", trip, member_id, position=result["position"], offer_note=offer)
    settle(unit, trip_id)
    return _status(unit, trip_id, member_id)


def accept(unit, trip_id, body):
    """Take a place freed in the late window."""
    trip = _open_trip(unit, trip_id)
    member_id = _subject_of(unit, body)
    booking = _booking(unit, trip_id, member_id)
    if booking is None:
        raise Refused("you are not on the waiting list for this trip")
    if booking["status"] == "waiting":
        if _size(booking) > _free(unit, trip):
            raise Refused("sorry, there is no free place for you; you are still on the list")
        _promote(unit, trip, member_id, automatic=False)
        _remind(unit, trip)
    return {"status": "going"}


def drop_out(unit, trip_id, body):
    """Leave a trip, or with guest_only just cancel the guest's place."""
    trip = _open_trip(unit, trip_id)
    member_id = _subject_of(unit, body)
    booking = _booking(unit, trip_id, member_id)
    if booking is None:
        raise Refused("not signed up for this trip")
    guest_only = body.get("guest_only") is True
    if guest_only:
        if not booking["guests"]:
            raise Refused("there is no guest on this booking")
        unit.run("UPDATE bookings SET guests='[]' WHERE trip_id=? AND member_id=?",
                 trip_id, member_id)
        unit.record("guest_removed", trip_id, member_id, guests=booking["guests"])
        _tell(unit, "guest_removed", trip, member_id)
    else:
        _leave(unit, trip, booking)
        _tell(unit, "dropout", trip, member_id)
    _after_leaving(unit, trip, booking)
    return _status(unit, trip_id, member_id)


def _leave(unit, trip, booking):
    unit.run("UPDATE bookings SET status='dropped' WHERE trip_id=? AND member_id=?",
             trip["id"], booking["member_id"])
    _cancel_pending(unit, trip["id"], booking["member_id"])
    unit.record("dropped_out", trip["id"], booking["member_id"],
                was=booking["status"], guests=booking["guests"])


def _after_leaving(unit, trip, booking):
    """`booking` is how things stood before someone (or their guest) left."""
    freed = booking["status"] == "going"
    settle(unit, trip["id"], freed=freed)
    if freed and _in_late_window(unit, trip):
        name = unit.one("SELECT name FROM members WHERE id=?", booking["member_id"])["name"]
        _tell_contacts(unit, trip, f"A late drop-out by {name} or their guest.")


def release_all(unit, member_id):
    """Free a removed member's places on future trips."""
    rows = unit.all("SELECT t.id FROM trips t JOIN bookings b ON b.trip_id=t.id"
                    " WHERE b.member_id=? AND b.status<>'dropped' AND t.cancelled=0"
                    " AND t.starts_at>?", member_id, unit.now)
    for row in rows:
        trip = get(unit, row["id"])
        booking = _booking(unit, trip["id"], member_id)
        _leave(unit, trip, booking)
        _after_leaving(unit, trip, booking)

# ---------------------------------------------------------------- what organisers do

def _set_contacts(unit, trip_id, value):
    if not isinstance(value, list):
        raise Refused("contacts must be a list of organisers' member ids", 400)
    for member_id in value:
        whole_number(member_id, "contacts")
        if not unit.one("SELECT 1 FROM members WHERE id=? AND organiser=1 AND active=1",
                        member_id):
            raise Refused("every contact must be a current organiser", 400)
    unit.run("DELETE FROM contacts WHERE trip_id=?", trip_id)
    for member_id in set(value):
        unit.run("INSERT INTO contacts VALUES (?,?)", trip_id, member_id)


def _trip_fields(unit, body):
    """The editable fields present in a request, checked."""
    fields = {}
    if "title" in body:
        fields["title"] = " ".join(text(body, "title", required=True).split())
    if "starts_at" in body:
        fields["starts_at"] = moment(body, "starts_at")
        if fields["starts_at"] <= unit.now:
            raise Refused("starts_at must be in the future", 400)
    if "places" in body:
        fields["places"] = whole_number(body["places"], "places")
    if "description" in body:
        fields["description"] = text(body, "description", limit=4000)
    if "meeting_point" in body:
        fields["meeting_point"] = text(body, "meeting_point")
    return fields


def create(unit, body):
    for key in ("title", "starts_at", "places"):
        if key not in body:
            raise Refused(f"{key} is needed", 400)
    fields = _trip_fields(unit, body)
    columns = ", ".join(fields)  # names come from _trip_fields, never from the request
    marks = ", ".join("?" * len(fields))
    trip_id = unit.run(f"INSERT INTO trips ({columns}) VALUES ({marks})",
                       *fields.values()).lastrowid
    _set_contacts(unit, trip_id, body.get("contacts", [unit.actor["id"]]))
    unit.record("trip_created", trip_id, title=fields["title"],
                starts_at=iso(fields["starts_at"]), places=fields["places"])
    return trip_id


def edit(unit, trip_id, body):
    trip = get(unit, trip_id)
    fields = _trip_fields(unit, body)
    if fields and trip["cancelled"]:
        raise Refused("this trip has been cancelled and cannot be changed")
    if fields and trip["starts_at"] <= unit.now:
        raise Refused("this trip has already started and cannot be changed")
    if "contacts" in body:
        _set_contacts(unit, trip_id, body["contacts"])
        unit.record("contacts_changed", trip_id, contacts=body["contacts"])
    changed = {key: value for key, value in fields.items() if value != trip[key]}
    if not changed:
        return
    for key, value in changed.items():
        unit.run(f"UPDATE trips SET {key}=? WHERE id=?", value, trip_id)
    if "starts_at" in changed:  # places are kept; a fresh reminder is owed
        unit.run("UPDATE trips SET time_version=time_version+1 WHERE id=?", trip_id)
        _cancel_pending(unit, trip_id)
    before = {key: iso(trip[key]) if key == "starts_at" else trip[key] for key in changed}
    unit.record("trip_changed", trip_id, before=before)

    updated = get(unit, trip_id)
    labels = {"title": "name", "starts_at": "date or time", "meeting_point": "meeting point"}
    news = [label for key, label in labels.items() if key in changed]
    if news:
        for status in ("going", "waiting"):
            for booking in _bookings(unit, trip_id, status):
                _tell(unit, "trip_changed", updated, booking["member_id"],
                      changes=", ".join(news), by_note="")
    settle(unit, trip_id, freed=updated["places"] > trip["places"])


def cancel(unit, trip_id, body):
    trip = get(unit, trip_id)
    if trip["cancelled"]:
        return  # already done
    if trip["starts_at"] <= unit.now:
        raise Refused("this trip has already started and cannot be cancelled")
    reason = text(body, "reason", limit=1000)
    unit.run("UPDATE trips SET cancelled=1, cancel_reason=? WHERE id=?", reason, trip_id)
    _cancel_pending(unit, trip_id)
    unit.record("trip_cancelled", trip_id, reason=reason)
    for status in ("going", "waiting"):
        for booking in _bookings(unit, trip_id, status):
            _tell(unit, "cancelled", trip, booking["member_id"],
                  reason_note=f"Reason: {reason}" if reason else "", by_note="")
