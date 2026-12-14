"""Places and the waiting list.

The rules, in short. A "pair" is a member with a guest; they need two places.
* Before the late window a free place goes to the first in line who fits. If only
  pairs are waiting, a single place is held for the first of them (claim_hours) to
  take alone; if they don't, it passes on.
* In the late window nothing moves by itself: everyone waiting is told and the
  first to accept gets it.
`settle` applies these rules after anything changes, and as time passes.
"""

from . import wording
from .context import display_name
from .errors import Refused

# What settle() reports about a member, and the kind of mail that says it.
MOVED_UP, HELD, OFFERED, GONE = "promoted", "place_offered", "place_free", "place_gone"


def size(booking):
    return 2 if booking["guest_name"] else 1


def booking_of(ctx, trip_id, member_id):
    return ctx.db.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                      trip_id, member_id)


def bookings(ctx, trip_id, status=None):
    """In the order people joined."""
    rows = ctx.db.all("SELECT * FROM bookings WHERE trip_id = ? ORDER BY id", trip_id)
    return [row for row in rows if status in (None, row["status"])]


def waiting(ctx, trip_id):
    return bookings(ctx, trip_id, "waiting")


def taken(ctx, trip_id):
    return sum(size(b) for b in bookings(ctx, trip_id, "going"))


def free_places(ctx, trip):
    """Negative when the trip is over-full."""
    return trip["places"] - taken(ctx, trip["id"])


def position(ctx, booking):
    return 1 + sum(1 for b in waiting(ctx, booking["trip_id"]) if b["id"] < booking["id"])


def ordinal(number):
    if 10 <= number % 100 <= 20:
        return f"{number}th"
    return f"{number}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th') }"


def places_are_free(number):
    return "One place is free now." if number == 1 else f"{number} places are free now."


def status_of(ctx, trip_id, member_id):
    booking = booking_of(ctx, trip_id, member_id)
    if not booking:
        return {"status": "not_signed_up"}
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(ctx, booking)}


def _change(ctx, booking_id, **values):
    columns = ", ".join(f"{name} = ?" for name in values)
    ctx.db.run(f"UPDATE bookings SET {columns} WHERE id = ?", *values.values(), booking_id)


def _promote(ctx, booking, automatic=True):
    _change(ctx, booking["id"], status="going", hold_until=None, passed=0, told=0, late_told=0)
    if automatic:
        ctx.record("moved_up", booking["member_id"], booking["trip_id"], automatic=True)


# -- settling ------------------------------------------------------------
def settle(ctx, trip, freed=False):
    """Apply the waiting-list rules. `freed` says a place has just come free.

    Returns {member_id: event} for the people who now need telling.
    """
    events = {}
    if trip["cancelled"] or trip["starts_at"] <= ctx.now:
        return events
    if freed:  # a newly freed place is a new chance, even for those who let one lapse
        ctx.db.run("UPDATE bookings SET passed = 0 WHERE trip_id = ?", trip["id"])
    if ctx.in_late_window(trip):
        _settle_late(ctx, trip, freed, events)
    else:
        _settle_early(ctx, trip, events)
    if free_places(ctx, trip) <= 0:
        for b in waiting(ctx, trip["id"]):
            if b["told"]:
                _change(ctx, b["id"], told=0, late_told=0, hold_until=None)
                events[b["member_id"]] = GONE
    return events


def _settle_late(ctx, trip, freed, events):
    for b in waiting(ctx, trip["id"]):
        if b["hold_until"] is not None:  # holds end: now it is first to accept
            _change(ctx, b["id"], hold_until=None, late_told=0)
    if free_places(ctx, trip) > 0:
        for b in waiting(ctx, trip["id"]):
            if freed or not b["late_told"]:
                _change(ctx, b["id"], told=1, late_told=1)
                events[b["member_id"]] = OFFERED


def _holds(ctx, trip_id):
    return [b for b in waiting(ctx, trip_id) if b["hold_until"] is not None]


def _hold(ctx, trip, booking, events):
    deadline = min(ctx.now + ctx.config["claim_hours"] * 3600,
                   trip["starts_at"] - ctx.config["late_window_hours"] * 3600)
    _change(ctx, booking["id"], hold_until=deadline, told=1)
    ctx.record("place_held", booking["member_id"], trip["id"], automatic=True)
    events[booking["member_id"]] = HELD


def _settle_early(ctx, trip, events):
    trip_id = trip["id"]
    ctx.db.run("UPDATE bookings SET late_told = 0 WHERE trip_id = ? AND late_told", trip_id)
    lapsed = [b for b in _holds(ctx, trip_id) if b["hold_until"] <= ctx.now]
    for b in lapsed:
        _change(ctx, b["id"], hold_until=None, passed=1)
        ctx.record("hold_lapsed", b["member_id"], trip_id, automatic=True)
    if lapsed and free_places(ctx, trip) > len(_holds(ctx, trip_id)):
        # It passes to the next pair, unless someone needing one place is ahead of them.
        for b in waiting(ctx, trip_id):
            if size(b) == 1:
                break
            if not b["passed"] and b["hold_until"] is None:
                _hold(ctx, trip, b, events)
                break

    while _move_up_next(ctx, trip, events):
        pass

    free = max(free_places(ctx, trip), 0)
    for b in _holds(ctx, trip_id)[free:]:  # fewer places than holds
        _change(ctx, b["id"], hold_until=None)
    spare = free - len(_holds(ctx, trip_id))
    for b in waiting(ctx, trip_id):
        if spare <= 0:
            break
        if size(b) == 2 and not b["passed"] and b["hold_until"] is None:
            _hold(ctx, trip, b, events)
            spare -= 1


def _move_up_next(ctx, trip, events):
    """Give a place to the first in line who fits. False if nobody does."""
    line = waiting(ctx, trip["id"])
    open_places = free_places(ctx, trip) - len(_holds(ctx, trip["id"]))
    first_pair = next((b["id"] for b in line if size(b) == 2), None)
    for b in line:
        # A held place counts for its holder, but never lets one pair jump another.
        own = b["hold_until"] is not None and (size(b) == 1 or b["id"] == first_pair)
        if size(b) <= open_places + own:
            _promote(ctx, b)
            events[b["member_id"]] = MOVED_UP
            return True
    return False


# -- telling people ------------------------------------------------------
def phrases_for(ctx, trip, member_id, event):
    """The sentences that explain a settle() event to that member."""
    booking = booking_of(ctx, trip["id"], member_id)
    guest = booking["guest_name"]
    if event == MOVED_UP:
        return [wording.phrase("now_going")] + (
            [wording.phrase("guest", guest=guest)] if guest else [])
    if event == HELD:
        return [wording.phrase("held", guest=guest, until=ctx.spoken(booking["hold_until"]))]
    if event == GONE:
        return [wording.phrase("gone", position=ordinal(position(ctx, booking)))]
    free = free_places(ctx, trip)
    lines = [wording.phrase("offered", free_places=places_are_free(free))]
    if guest and free == 1:
        lines.append(wording.phrase("alone", guest=guest))
    return lines


def announce(ctx, trip, events):
    for member_id, event in events.items():
        ctx.mail_member(event, member_id, trip, phrases_for(ctx, trip, member_id, event))


def tell_contacts(ctx, trip, reason):
    """A late change: the trip's contacts may need to phone people."""
    line = []
    for number, b in enumerate(waiting(ctx, trip["id"]), 1):
        person = ctx.member(b["member_id"])
        line.append(f"{number}. {display_name(person)} {person['phone'] or '(no phone number)'}")
    free = max(free_places(ctx, trip), 0)
    free_text = {0: "The trip is still full.", 1: "1 place is now free."}.get(
        free, f"{free} places are now free.")
    subject, body = wording.render(
        "place_opened", name="organiser", trip=trip["title"], note=reason,
        when=ctx.spoken(trip["starts_at"]), free_places=free_text,
        waiting="\n".join(line) or "Nobody is waiting.")
    for address in ctx.reply_to(trip["id"]):
        ctx.queue("place_opened", address, subject, body, trip=trip)


# -- what members (and organisers for them) do ---------------------------
def open_trip(ctx, trip_id):
    trip = ctx.trip(trip_id)
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")
    if trip["starts_at"] <= ctx.now:
        raise Refused("This trip has started.")
    return trip


def sign_up(ctx, trip_id, member_id, guest_given, guest):
    """Sign up, or (on an existing booking, when `guest_given`) change the guest."""
    trip = open_trip(ctx, trip_id)
    if not ctx.member(member_id)["active"]:
        raise Refused("That person is no longer a member.")
    booking = booking_of(ctx, trip_id, member_id)
    on_behalf = member_id != ctx.actor["id"]
    if not booking:
        _new_booking(ctx, trip, member_id, guest, on_behalf)
    elif guest_given and guest != booking["guest_name"]:
        _change_guest(ctx, trip, booking, guest, on_behalf)
    elif (on_behalf and booking["status"] == "waiting" and ctx.in_late_window(trip)
          and size(booking) <= free_places(ctx, trip)):
        _give_place(ctx, trip, booking, "signup", on_behalf)
    return status_of(ctx, trip_id, member_id)


def _behalf_phrases(on_behalf):
    return [wording.phrase("by_organiser")] if on_behalf else []


def _new_booking(ctx, trip, member_id, guest, on_behalf):
    # In the late window a free place is kept for those already waiting,
    # unless an organiser is doing the signing up.
    others_waiting = bool(waiting(ctx, trip["id"]))
    ctx.db.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) "
               "VALUES (?, ?, 'waiting', ?)", trip["id"], member_id, guest)
    booking = booking_of(ctx, trip["id"], member_id)
    if (ctx.in_late_window(trip) and (on_behalf or not others_waiting)
            and size(booking) <= free_places(ctx, trip)):
        _promote(ctx, booking, automatic=False)
    events = settle(ctx, trip)
    own = events.pop(member_id, None)
    booking = booking_of(ctx, trip["id"], member_id)
    going = booking["status"] == "going"
    ctx.record("signup" if going else "joined_waiting_list", member_id, trip["id"],
               guest_name=guest)
    phrases = _behalf_phrases(on_behalf)
    if guest:
        phrases.append(wording.phrase("guest", guest=guest))
    if not going:
        phrases.append(wording.phrase("position", position=ordinal(position(ctx, booking))))
        if own:
            phrases += phrases_for(ctx, trip, member_id, own)
    ctx.mail_member("signed_up" if going else "waiting", member_id, trip, phrases)
    announce(ctx, trip, events)


def _change_guest(ctx, trip, booking, guest, on_behalf):
    member_id, old = booking["member_id"], booking["guest_name"]
    going = booking["status"] == "going"
    if going and guest and not old:
        room = free_places(ctx, trip) - len(_holds(ctx, trip["id"]))
        kept_for_waiting = (ctx.in_late_window(trip) and waiting(ctx, trip["id"])
                            and not on_behalf)
        if room < 1 or kept_for_waiting:
            raise Refused("There isn't room for your guest. Your booking is unchanged.")
    _change(ctx, booking["id"], guest_name=guest)
    action = "guest_removed" if not guest else "guest_renamed" if old else "guest_added"
    ctx.record(action, member_id, trip["id"], guest_name=guest or old)
    freed = going and not guest
    booking = booking_of(ctx, trip["id"], member_id)
    given = (not going and not guest and on_behalf and ctx.in_late_window(trip)
             and free_places(ctx, trip) >= 1)
    if given:
        _promote(ctx, booking, automatic=False)
    events = settle(ctx, trip, freed)
    own = events.pop(member_id, None) or (MOVED_UP if given else None)
    phrases = _behalf_phrases(on_behalf)
    if not guest:
        phrases.append(wording.phrase("guest_gone", guest=old))
    if own:
        phrases += phrases_for(ctx, trip, member_id, own)
    if guest and own != MOVED_UP:
        phrases.append(wording.phrase("guest", guest=guest))
    ctx.mail_member("promoted" if own == MOVED_UP else "guest_changed", member_id, trip, phrases)
    announce(ctx, trip, events)
    if freed and ctx.in_late_window(trip):
        tell_contacts(ctx, trip, wording.phrase(
            "dropped", who=f"The guest of {display_name(ctx.member(member_id))}"))


def _give_place(ctx, trip, booking, action, on_behalf):
    """Move one waiting booking into a place at someone's request."""
    member_id = booking["member_id"]
    phrases = _behalf_phrases(on_behalf)
    one_place_only = free_places(ctx, trip) < 2 or booking["hold_until"] is not None
    if booking["guest_name"] and one_place_only:  # the member comes alone
        _change(ctx, booking["id"], guest_name=None)
        phrases.append(wording.phrase("guest_gone", guest=booking["guest_name"]))
    _promote(ctx, booking, automatic=False)
    ctx.record(action, member_id, trip["id"])
    events = settle(ctx, trip)
    phrases += phrases_for(ctx, trip, member_id, MOVED_UP)
    ctx.mail_member("promoted", member_id, trip, phrases)
    announce(ctx, trip, events)


def accept(ctx, trip_id, member_id):
    trip = open_trip(ctx, trip_id)
    booking = booking_of(ctx, trip_id, member_id)
    if not booking:
        raise Refused("You are not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        place = f"You are still {ordinal(position(ctx, booking))} on the waiting list."
        if free_places(ctx, trip) <= 0:
            raise Refused(f"That place has been taken. {place}")
        if not ctx.in_late_window(trip) and booking["hold_until"] is None:
            raise Refused(f"There is no place being offered to you now. {place}")
        _give_place(ctx, trip, booking, "accept", member_id != ctx.actor["id"])
    return status_of(ctx, trip_id, member_id)


def remove_booking(ctx, trip, booking, reason):
    """Take someone off a trip and pass on what that frees."""
    ctx.db.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    freed = booking["status"] == "going"
    events = settle(ctx, trip, freed)
    announce(ctx, trip, events)
    if freed and ctx.in_late_window(trip):
        who = display_name(ctx.member(booking["member_id"]))
        tell_contacts(ctx, trip, wording.phrase(reason, who=who))


def drop_out(ctx, trip_id, member_id):
    trip = open_trip(ctx, trip_id)
    booking = booking_of(ctx, trip_id, member_id)
    if booking:  # pressing the button twice is harmless
        ctx.record("dropout", member_id, trip_id, was=booking["status"])
        ctx.mail_member("dropped_out", member_id, trip,
                        _behalf_phrases(member_id != ctx.actor["id"]))
        remove_booking(ctx, trip, booking, "dropped")
    return status_of(ctx, trip_id, member_id)
