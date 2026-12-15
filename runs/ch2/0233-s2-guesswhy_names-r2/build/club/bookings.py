"""Who is going, who is waiting, and the rules for moving between the two.

A trip keeps two ordered lists, `going` and `waiting`. Each entry is
{"member_id": id, "guests": [names]} and takes 1 + len(guests) places.
"""

from datetime import datetime, time, timedelta

from .errors import conflict
from .timeutil import parse_time


# ---- reading a trip -----------------------------------------------------
def size(entry):
    return 1 + len(entry["guests"])


def places_taken(trip):
    return sum(size(e) for e in trip["going"])


def places_free(trip):
    return trip["places"] - places_taken(trip)


def starts(trip):
    return parse_time(trip["starts_at"])


def has_started(ctx, trip):
    return ctx.now >= starts(trip)


def in_late_window(ctx, trip):
    return ctx.now >= starts(trip) - timedelta(hours=ctx.cfg["late_window_hours"])


def find(trip, member_id):
    """(list name, entry) for a member's booking, or (None, None)."""
    for name in ("going", "waiting"):
        for entry in trip[name]:
            if entry["member_id"] == member_id:
                return name, entry
    return None, None


def someone_waiting_could_fit(trip):
    free = places_free(trip)
    return any(size(e) <= free for e in trip["waiting"])


def is_open(ctx, trip):
    return not trip["cancelled"] and not has_started(ctx, trip)


def require_open(ctx, trip):
    if trip["cancelled"]:
        raise conflict("This trip has been cancelled.")
    if has_started(ctx, trip):
        raise conflict("This trip has already started.")


# ---- telling people -----------------------------------------------------
def tell_contacts(ctx, trip, text):
    """In the late window, tell the trip's contacts what changed (someone may need a phone call)."""
    if not in_late_window(ctx, trip):
        return
    for mid in trip["contacts"]:
        m = ctx.member(mid)
        if m and m["active"]:
            ctx.mailer.send("contact_notice", m, trip, changes=text)


# ---- handing out free places --------------------------------------------
def settle(ctx, trip):
    """Give free places to people waiting, or offer them in the late window.

    Outside the late window the first waiting entry that fits takes each free place; an entry
    that needs more than is free is passed over but keeps its position. In the late window
    nobody is promoted; everyone waiting is emailed once and the first to accept gets it.
    """
    if not is_open(ctx, trip):
        return
    if in_late_window(ctx, trip):
        if someone_waiting_could_fit(trip):
            if not trip["offer_open"]:
                trip["offer_open"] = True
                for entry in trip["waiting"]:
                    ctx.mailer.send("late_place", ctx.member(entry["member_id"]), trip)
        else:
            trip["offer_open"] = False
        return
    trip["offer_open"] = False
    i = 0
    while i < len(trip["waiting"]):
        entry = trip["waiting"][i]
        if size(entry) <= places_free(trip):
            trip["waiting"].pop(i)
            trip["going"].append(entry)
            member = ctx.member(entry["member_id"])
            ctx.record("promotion", None, member, trip)
            ctx.mailer.send("promotion", member, trip, guest_name=", ".join(entry["guests"]))
        else:
            i += 1


def release(ctx, trip, member_id):
    """Take a member (and their guests) off a trip without any settling or mail."""
    for name in ("going", "waiting"):
        trip[name] = [e for e in trip[name] if e["member_id"] != member_id]


# ---- reminders ----------------------------------------------------------
def reminder_time(ctx, trip):
    """reminder_days before the trip's local date, at reminder_hour club time."""
    local_start = starts(trip).astimezone(ctx.tz)
    day = local_start.date() - timedelta(days=ctx.cfg["reminder_days"])
    return datetime.combine(day, time(ctx.cfg["reminder_hour"]), tzinfo=ctx.tz)


def send_due_reminders(ctx):
    """Each person going gets one reminder per start time, as soon as it is due."""
    for trip in ctx.state["trips"].values():
        if not is_open(ctx, trip) or ctx.now < reminder_time(ctx, trip):
            continue
        for entry in trip["going"]:
            key = str(entry["member_id"])
            if trip["reminded"].get(key) == trip["starts_at"]:
                continue
            trip["reminded"][key] = trip["starts_at"]
            member = ctx.member(entry["member_id"])
            if member and member["active"]:
                ctx.mailer.send("reminder", member, trip, guest_name=", ".join(entry["guests"]))
