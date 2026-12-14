"""Trips, bookings, the waiting list and reminders.

The rules in brief:
* A booking is a member plus any guests; they are "going" or "waiting" together.
* A freed place goes to the first waiting booking that fits. One that is too big
  is passed over but keeps its spot.
* In the last `late_window_hours` before a trip nothing is handed out
  automatically: those waiting are emailed and the first to accept gets it.
* Nobody is ever taken off a trip because it has too few places.

Every change to who is on a trip goes through `_Change`, which applies the rules
above and tells the people who need to know.
"""

import json
from datetime import datetime, time, timedelta

from . import clock, fields, mail, members
from .errors import Refused

MAX_PLACES = 10000


# --- reading ---

def _find(ctx, trip_id):
    row = ctx.db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if row is None:
        raise Refused(404, "There is no such trip.")
    return row


def _started(ctx, trip):
    return trip["starts_at"] <= clock.iso(ctx.now)


def _find_open(ctx, trip_id):
    """A trip that can still be changed, or refuse saying why not."""
    trip = _find(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if _started(ctx, trip):
        raise Refused(409, "This trip has already started.")
    return trip


def _is_late(ctx, trip):
    window = timedelta(hours=ctx.config.late_window_hours)
    return clock.parse(trip["starts_at"]) - ctx.now <= window


def _bookings(ctx, trip_id, status=None):
    """Bookings in the order they were made, with the member's details."""
    rows = ctx.db.execute(
        "SELECT b.*, m.name, m.email, m.phone FROM bookings b"
        " JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id", (trip_id,))
    return [dict(r, guests=json.loads(r["guests"])) for r in rows
            if status is None or r["status"] == status]


def _booking(ctx, trip_id, member_id):
    return next((b for b in _bookings(ctx, trip_id) if b["member_id"] == member_id), None)


def _size(booking):
    return 1 + len(booking["guests"])


def _taken(ctx, trip_id):
    return sum(_size(b) for b in _bookings(ctx, trip_id, "going"))


def _free(ctx, trip):
    return max(0, trip["places"] - _taken(ctx, trip["id"]))


def _spare(ctx, trip):
    """Free places that nobody on the waiting list could use."""
    free = _free(ctx, trip)
    for booking in _bookings(ctx, trip["id"], "waiting"):
        if _size(booking) <= free:
            free -= _size(booking)
    return free


def _status(ctx, trip_id, member_id):
    waiting = [b["member_id"] for b in _bookings(ctx, trip_id, "waiting")]
    if member_id in waiting:
        return {"status": "waiting", "position": waiting.index(member_id) + 1}
    return {"status": "going"}


def _contacts(ctx, trip_id):
    return ctx.db.execute(
        "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id",
        (trip_id,)).fetchall()


def _contact_addresses(ctx, trip_id):
    """Where replies and alerts about a trip go."""
    addresses = [m["email"] for m in _contacts(ctx, trip_id)]
    if addresses:
        return addresses
    if ctx.config.club_contact:
        return [ctx.config.club_contact]
    first = ctx.db.execute(
        "SELECT email FROM members WHERE organiser = 1 AND active = 1 ORDER BY id").fetchone()
    return [first["email"]]


def _short_name(name):
    """'Mary Ann Owens' -> 'Mary O.'"""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def _describe(ctx, trip):
    start = clock.parse(trip["starts_at"])
    result = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "starts_at_local": clock.local_date_time(start, ctx.config.tz),
        "places": trip["places"],
        "places_taken": _taken(ctx, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
    }
    mine = _booking(ctx, trip["id"], ctx.user["id"])
    result["my_status"] = None
    if mine:
        status = _status(ctx, trip["id"], mine["member_id"])
        result["my_status"] = status["status"]
        result["my_guests"] = mine["guests"]
        if "position" in status:
            result["my_position"] = status["position"]
    return result


def listing(ctx, body, include_past=False):
    rows = ctx.db.execute("SELECT * FROM trips ORDER BY starts_at, id").fetchall()
    return 200, {"trips": [_describe(ctx, t) for t in rows
                           if include_past or not _started(ctx, t)]}


def show(ctx, body, trip_id):
    trip = _find(ctx, trip_id)
    result = _describe(ctx, trip)
    if ctx.user["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [{
                "member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                "guests": b["guests"], "guest_name": b["guests"][0] if b["guests"] else None,
            } for b in _bookings(ctx, trip_id, status)]
        result["contacts"] = [m["id"] for m in _contacts(ctx, trip_id)]
    elif result["my_status"] == "going":
        names = []
        for b in _bookings(ctx, trip_id, "going"):
            if b["member_id"] == ctx.user["id"]:
                continue
            extra = len(b["guests"])
            suffix = "" if not extra else " + guest" if extra == 1 else f" + {extra} guests"
            names.append(_short_name(b["name"]) + suffix)
        result["going"] = names
    return 200, result


# --- emails ---

def _values(ctx, trip, **extra):
    values = {
        "trip": trip["title"],
        "when": clock.spoken(clock.parse(trip["starts_at"]), ctx.config.tz),
        "behalf_line": "",
        "guest_line": "",
        "offer_line": "",
    }
    values.update(extra)
    return values


def _email_member(ctx, kind, trip, booking, **extra):
    """Email the member of a booking about their trip."""
    guests = " and ".join(booking["guests"])
    values = _values(ctx, trip, name=booking["name"], **extra)
    if guests:
        values["guest_line"] = mail.phrase("with_guest", guest=guests)
    mail.queue(ctx, kind, booking["email"], values,
               reply_to=_contact_addresses(ctx, trip["id"]),
               trip_id=trip["id"], member_id=booking["member_id"])


def _on_behalf_line(ctx, member_id):
    return "" if member_id == ctx.user["id"] else mail.phrase("by_organiser")


# --- the rules for places ---

class _Change:
    """Wrap a change to a trip's places or bookings:

        with _Change(ctx, trip_id) as change:
            ...change the database...

    On leaving, freed places are handed out (or, late on, offered) and the
    trip's contacts get one alert covering anything they may need to phone about.
    """

    def __init__(self, ctx, trip_id):
        self.ctx = ctx
        self.trip_id = trip_id
        self.news = []  # (phrase key, member name) for the contacts

    def __enter__(self):
        self.free_before = _free(self.ctx, _find(self.ctx, self.trip_id))
        return self

    def __exit__(self, error_type, error, traceback):
        if error_type:
            return
        ctx = self.ctx
        trip = _find(ctx, self.trip_id)
        if trip["cancelled"] or _started(ctx, trip):
            return
        late = _is_late(ctx, trip)
        if not late:
            self._fill(trip)
            return
        waiting = _bookings(ctx, self.trip_id, "waiting")
        free = _free(ctx, trip)
        if free > self.free_before and waiting:
            for booking in waiting:
                short = _size(booking) - free
                offer = mail.phrase("need_more", size=_size(booking), free=free) if short > 0 \
                    else mail.phrase("can_accept")
                _email_member(ctx, "place_free", trip, booking, free=free, offer_line=offer)
            self.news.append(("alert_place_free", ""))
        if self.news:
            lines = "\n".join(mail.phrase(key, member=name, free=free, waiting=len(waiting))
                              for key, name in self.news)
            for address in _contact_addresses(ctx, self.trip_id):
                mail.queue(ctx, "organiser_alert", address,
                           _values(ctx, trip, news=lines, taken=_taken(ctx, self.trip_id),
                                   places=trip["places"]),
                           reply_to=_contact_addresses(ctx, self.trip_id), trip_id=self.trip_id)

    def _fill(self, trip):
        free = _free(self.ctx, trip)
        for booking in _bookings(self.ctx, self.trip_id, "waiting"):
            if _size(booking) <= free:
                free -= _size(booking)
                _promote(self.ctx, trip, booking)
                self.ctx.record("promoted", self.trip_id, booking["member_id"], actor=False)


def _promote(ctx, trip, booking, behalf_line=""):
    ctx.db.execute("UPDATE bookings SET status = 'going' WHERE id = ?", (booking["id"],))
    _email_member(ctx, "promoted", trip, booking, behalf_line=behalf_line)


def _withdraw_reminders(ctx, trip_id, member_id=None):
    """Forget reminders not yet sent, so that stale ones never go."""
    query = " FROM mail WHERE kind = 'reminder' AND sent_at IS NULL AND gave_up = 0" \
            " AND trip_id = ?"
    args = [trip_id]
    if member_id is not None:
        query += " AND member_id = ?"
        args.append(member_id)
    for row in ctx.db.execute("SELECT member_id" + query, args).fetchall():
        ctx.db.execute("DELETE FROM reminders WHERE trip_id = ? AND member_id = ?",
                       (trip_id, row["member_id"]))
    ctx.db.execute("DELETE" + query, args)


def _delete_booking(ctx, booking):
    ctx.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
    _withdraw_reminders(ctx, booking["trip_id"], booking["member_id"])


# --- signing up and dropping out ---

def _subject_member(ctx, body):
    """Whom the request is about: the caller, or for organisers anyone named."""
    member_id = body.get("member_id")
    if member_id is None or member_id == ctx.user["id"]:
        return ctx.user
    if not ctx.user["organiser"]:
        raise Refused(403, "Only organisers can do that for someone else.")
    return members.find(ctx, member_id)


def _requested_guests(ctx, body):
    """The guest names asked for, or None if the request does not mention guests."""
    if "guest_names" in body:
        names = body["guest_names"]
        if not isinstance(names, list):
            raise Refused(400, "'guest_names' must be a list.")
    elif "guest_name" in body:
        names = [] if body["guest_name"] in (None, "") else [body["guest_name"]]
    else:
        return None
    return [fields.text({"guest_name": n}, "guest_name", max_length=100) for n in names]


def _check_guest_limit(ctx, guests, already):
    limit = ctx.config.guests_per_member
    # A booking made before the limit was lowered may keep what it has.
    if len(guests) > max(limit, already):
        raise Refused(400, f"You may bring at most {limit} guest(s) on a trip.")


def signup(ctx, body, trip_id):
    """Sign up, join the waiting list, or change the guest on a booking."""
    trip = _find_open(ctx, trip_id)
    member = _subject_member(ctx, body)
    guests = _requested_guests(ctx, body)
    over_limit = fields.flag(body, "over_limit")
    if over_limit and not ctx.user["organiser"]:
        raise Refused(403, "Only organisers can go over a trip's places.")
    booking = _booking(ctx, trip_id, member["id"])
    behalf = _on_behalf_line(ctx, member["id"])

    with _Change(ctx, trip_id) as change:
        if booking is None:
            guests = guests or []
            _check_guest_limit(ctx, guests, 0)
            status = "going" if over_limit or 1 + len(guests) <= _spare(ctx, trip) else "waiting"
            ctx.db.execute(
                "INSERT INTO bookings (trip_id, member_id, status, guests) VALUES (?, ?, ?, ?)",
                (trip_id, member["id"], status, json.dumps(guests)))
            ctx.record("signed_up" if status == "going" else "joined_waiting_list",
                       trip_id, member["id"], guests=guests, over_limit=over_limit)
            booking = _booking(ctx, trip_id, member["id"])
            offer = ""
            if status == "waiting" and _size(booking) <= _free(ctx, trip):
                offer = mail.phrase("can_accept")
            _email_member(ctx, "confirmation" if status == "going" else "waiting",
                          trip, booking, behalf_line=behalf, offer_line=offer)
        else:
            if guests is not None and guests != booking["guests"]:
                _change_guests(ctx, trip, booking, guests, over_limit, behalf)
                booking = _booking(ctx, trip_id, member["id"])
            if over_limit and booking["status"] == "waiting":
                _promote(ctx, trip, booking, behalf)
                ctx.record("promoted", trip_id, member["id"], over_limit=True)
                change.news.append(("alert_promoted", member["name"]))
    return 200, _status(ctx, trip_id, member["id"])


def _change_guests(ctx, trip, booking, guests, over_limit, behalf):
    _check_guest_limit(ctx, guests, len(booking["guests"]))
    extra = len(guests) - len(booking["guests"])
    if booking["status"] == "going" and extra > 0 and not over_limit \
            and extra > _spare(ctx, trip):
        raise Refused(409, "There is no room for a guest on this trip. Your booking is unchanged.")
    ctx.db.execute("UPDATE bookings SET guests = ? WHERE id = ?",
                   (json.dumps(guests), booking["id"]))
    ctx.record("guest_changed", trip["id"], booking["member_id"],
               before=booking["guests"], after=guests)
    changed = dict(booking, guests=guests)
    offer = ""
    # Late on, a smaller party may now fit a free place. (Earlier it is simply promoted.)
    if booking["status"] == "waiting" and _is_late(ctx, trip) and _size(changed) <= _free(ctx, trip):
        offer = mail.phrase("can_accept")
    status_line = mail.phrase("you_are_" + booking["status"])
    _email_member(ctx, "guest_changed", trip, changed,
                  behalf_line=behalf, offer_line=offer, status_line=status_line)


def dropout(ctx, body, trip_id):
    trip = _find_open(ctx, trip_id)
    member = _subject_member(ctx, body)
    booking = _booking(ctx, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "There is no booking on this trip to drop.")
    with _Change(ctx, trip_id) as change:
        _delete_booking(ctx, booking)
        ctx.record("dropped_out", trip_id, member["id"],
                   was=booking["status"], guests=booking["guests"])
        _email_member(ctx, "dropped_out", trip, booking,
                      behalf_line=_on_behalf_line(ctx, member["id"]))
        change.news.append(("alert_dropped_out", member["name"]))
    return 200, {"status": "dropped"}


def accept(ctx, body, trip_id):
    """Take a free place from the waiting list (needed in the late window)."""
    trip = _find_open(ctx, trip_id)
    member = _subject_member(ctx, body)
    booking = _booking(ctx, trip_id, member["id"])
    if booking and booking["status"] == "going":
        return 200, {"status": "going"}
    if booking is None:
        raise Refused(409, "Join the waiting list first.")
    if _size(booking) > _free(ctx, trip):
        raise Refused(409, "Sorry, there is no longer room. You are still on the waiting list.")
    with _Change(ctx, trip_id) as change:
        _promote(ctx, trip, booking, _on_behalf_line(ctx, member["id"]))
        ctx.record("accepted", trip_id, member["id"])
        change.news.append(("alert_accepted", member["name"]))
    return 200, {"status": "going"}


def release_member(ctx, member):
    """Take a removed member off future trips, without emailing them."""
    ctx.db.execute(
        "DELETE FROM contacts WHERE member_id = ? AND trip_id IN"
        " (SELECT id FROM trips WHERE starts_at > ?)", (member["id"], clock.iso(ctx.now)))
    rows = ctx.db.execute(
        "SELECT t.id FROM bookings b JOIN trips t ON t.id = b.trip_id"
        " WHERE b.member_id = ? AND t.starts_at > ? AND t.cancelled = 0 ORDER BY t.starts_at",
        (member["id"], clock.iso(ctx.now))).fetchall()
    for row in rows:
        booking = _booking(ctx, row["id"], member["id"])
        with _Change(ctx, row["id"]) as change:
            _delete_booking(ctx, booking)
            ctx.record("dropped_out", row["id"], member["id"],
                       was=booking["status"], guests=booking["guests"], reason="member removed")
            change.news.append(("alert_dropped_out", member["name"]))


# --- setting trips up (organisers) ---

def _future_start(ctx, body):
    start = fields.time(body, "starts_at")
    if start <= ctx.now:
        raise Refused(400, "A trip must start in the future.")
    return clock.iso(start)


def _set_contacts(ctx, trip_id, ids):
    if not isinstance(ids, list):
        raise Refused(400, "'contacts' must be a list of organiser ids.")
    for member_id in ids:
        if not members.find(ctx, member_id)["organiser"]:
            raise Refused(400, "Only organisers can be a trip's contacts.")
    ctx.db.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    for member_id in set(ids):
        ctx.db.execute("INSERT INTO contacts VALUES (?, ?)", (trip_id, member_id))


def create(ctx, body):
    title = fields.text(body, "title", max_length=120)
    start = _future_start(ctx, body)
    places = fields.whole_number(body, "places", 1, MAX_PLACES)
    trip_id = ctx.db.execute(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
        (title, start, places)).lastrowid
    _set_contacts(ctx, trip_id, body.get("contacts", [ctx.user["id"]]))
    ctx.record("trip_created", trip_id, title=title, starts_at=start, places=places)
    return 201, {"id": trip_id}


def edit(ctx, body, trip_id):
    trip = _find_open(ctx, trip_id)
    new = {}
    if "title" in body:
        new["title"] = fields.text(body, "title", max_length=120)
    if "starts_at" in body:
        # Sending the current time back unchanged is always fine.
        new["starts_at"] = _future_start(ctx, body)
    if "places" in body:
        new["places"] = fields.whole_number(body, "places", 1, MAX_PLACES)
    changes = {k: [trip[k], v] for k, v in new.items() if trip[k] != v}

    with _Change(ctx, trip_id):
        for column in changes:  # only ever title, starts_at or places
            ctx.db.execute(f"UPDATE trips SET {column} = ? WHERE id = ?", (new[column], trip_id))
        if "contacts" in body:
            before = [m["id"] for m in _contacts(ctx, trip_id)]
            _set_contacts(ctx, trip_id, body["contacts"])
            after = [m["id"] for m in _contacts(ctx, trip_id)]
            if before != after:
                changes["contacts"] = [before, after]
        if "starts_at" in changes:
            _withdraw_reminders(ctx, trip_id)
        if "title" in changes or "starts_at" in changes:
            _announce_change(ctx, _find(ctx, trip_id), trip, changes)
        if changes:
            ctx.record("trip_changed", trip_id, **changes)
    return 200, {}


def _announce_change(ctx, trip, old, changes):
    lines = []
    if "title" in changes:
        lines.append(mail.phrase("new_title", old=old["title"], new=trip["title"]))
    if "starts_at" in changes:
        old_when = clock.spoken(clock.parse(old["starts_at"]), ctx.config.tz)
        new_when = clock.spoken(clock.parse(trip["starts_at"]), ctx.config.tz)
        lines.append(mail.phrase("new_time", old=old_when, new=new_when))
    for booking in _bookings(ctx, trip["id"]):
        _email_member(ctx, "changed", trip, booking, changes="\n".join(lines),
                      status_line=mail.phrase("you_are_" + booking["status"]))


def cancel(ctx, body, trip_id):
    trip = _find_open(ctx, trip_id)
    ctx.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    _withdraw_reminders(ctx, trip_id)
    for booking in _bookings(ctx, trip_id):
        _email_member(ctx, "cancelled", trip, booking)
    ctx.record("trip_cancelled", trip_id)
    return 200, {}


# --- reminders ---

def _reminder_time(ctx, start):
    day = start.astimezone(ctx.config.tz).date() - timedelta(days=ctx.config.reminder_days)
    return datetime.combine(day, time(ctx.config.reminder_hour), tzinfo=ctx.config.tz)


def queue_due_reminders(ctx):
    """Queue every reminder that is due and not yet done. Safe to call at any time.

    This covers the set time, late sign-ups and promotions, moved trips, and
    catching up after the server has been down.
    """
    trips = ctx.db.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?",
        (clock.iso(ctx.now),)).fetchall()
    for trip in trips:
        if ctx.now < _reminder_time(ctx, clock.parse(trip["starts_at"])):
            continue
        done = {r["member_id"] for r in ctx.db.execute(
            "SELECT member_id FROM reminders WHERE trip_id = ? AND starts_at = ?",
            (trip["id"], trip["starts_at"]))}
        for booking in _bookings(ctx, trip["id"], "going"):
            if booking["member_id"] not in done:
                _email_member(ctx, "reminder", trip, booking)
                ctx.db.execute("INSERT OR REPLACE INTO reminders VALUES (?, ?, ?)",
                               (trip["id"], booking["member_id"], trip["starts_at"]))


# --- history ---

def history(ctx, body):
    rows = ctx.db.execute(
        "SELECT l.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title"
        " FROM log l LEFT JOIN members a ON a.id = l.actor_id"
        " LEFT JOIN members m ON m.id = l.member_id"
        " LEFT JOIN trips t ON t.id = l.trip_id ORDER BY l.id")
    return 200, {"log": [{
        "at": r["at"],
        "at_local": clock.local_date_time(clock.parse(r["at"]), ctx.config.tz),
        "actor_id": r["actor_id"], "actor_name": r["actor_name"],
        "action": r["action"],
        "trip_id": r["trip_id"], "trip_title": r["trip_title"],
        "member_id": r["member_id"], "member_name": r["member_name"],
        "details": json.loads(r["details"]),
    } for r in rows]}
