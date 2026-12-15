"""Trips, sign-ups, the waiting list and the late-window offer.

The rules, in short:
 * A freed place goes to the first waiting person it fits (a member with a guest needs two
   places; if only one is free they are passed over but keep their position).
 * In the last `late_window_hours` a freed place is not handed out: everyone waiting is
   emailed and the first to accept (POST /trips/{id}/accept) gets it.
 * Cutting places below the number going leaves everyone where they are; nobody is removed.
 * Sign-ups and drop-outs stop when the trip starts or is cancelled.
"""
from datetime import datetime, timedelta

from . import notify
from .errors import bad_request, conflict, forbidden, not_found
from .model import (entry_size, find_entry, free_places, get_member, get_trip, going,
                    in_late_window, has_started, next_id, places_taken, record, require_text,
                    short_name, trip_start, waiting, waiting_position)
from .timeutil import UTC, format_time, human_time, parse_time

CLOSED = "That trip has started, so it can no longer be changed."


# ---- reading -------------------------------------------------------------------------------

def _person(ctx, entry, with_guest_name):
    member = ctx.state["members"][str(entry["member_id"])]
    out = {"member_id": member["id"], "name": member["name"], "phone": member["phone"]}
    if entry["guest_name"] and with_guest_name:
        out["guest_name"] = entry["guest_name"]
    return out


def my_status(trip, member_id):
    entry = find_entry(trip, member_id)
    if entry is None:
        return {"status": None}
    out = {"status": entry["status"]}
    if entry["status"] == "waiting":
        out["position"] = waiting_position(trip, member_id)
    if entry["guest_name"]:
        out["guest_name"] = entry["guest_name"]
    return out


def view(ctx, trip, viewer, detail=False):
    """A trip as `viewer` may see it. Organisers see names and phones; a member with a place
    sees the others going by short name; anyone else sees only the count."""
    out = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
           "places": trip["places"], "places_taken": places_taken(trip),
           "cancelled": trip["cancelled"]}
    if trip["cancelled"] and trip["cancel_reason"]:
        out["cancel_reason"] = trip["cancel_reason"]
    mine = my_status(trip, viewer["id"])
    out["my_status"] = mine["status"]
    if "position" in mine:
        out["my_position"] = mine["position"]
    if "guest_name" in mine:
        out["my_guest_name"] = mine["guest_name"]
    if not detail:
        return out
    if viewer["organiser"]:
        out["going"] = [_person(ctx, e, True) for e in going(trip)]
        out["waiting"] = [_person(ctx, e, True) for e in waiting(trip)]
        out["contacts"] = list(trip["contacts"])
    elif mine["status"] == "going":
        names = []
        for entry in going(trip):
            if entry["member_id"] != viewer["id"]:
                name = short_name(ctx.state["members"][str(entry["member_id"])]["name"])
                names.append(name + (" + guest" if entry["guest_name"] else ""))
        out["going"] = names
    return out


def list_trips(ctx, viewer, include_past):
    now = ctx.now()
    chosen = [t for t in ctx.state["trips"].values() if include_past or trip_start(t) > now]
    chosen.sort(key=lambda t: (t["starts_at"], t["id"]))
    return [view(ctx, t, viewer) for t in chosen]


# ---- trip set-up ---------------------------------------------------------------------------

def _valid_start(ctx, value):
    try:
        start = parse_time(value)
    except (ValueError, TypeError):
        raise bad_request("starts_at must be a date and time like 2027-05-01T08:00:00Z.")
    if start <= ctx.now():
        raise bad_request("starts_at must be in the future.")
    return start


def _valid_places(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise bad_request("places must be a whole number, at least 1.")
    return value


def _valid_contacts(ctx, value):
    if not isinstance(value, list) or not all(isinstance(i, int) and not isinstance(i, bool)
                                              for i in value):
        raise bad_request("contacts must be a list of organiser ids.")
    for member_id in value:
        member = get_member(ctx, member_id)
        if not member or not member["active"] or not member["organiser"]:
            raise bad_request(f"contacts: {member_id} is not a current organiser.")
    return list(dict.fromkeys(value))


def create_trip(ctx, actor, data):
    title = require_text(data, "title")
    start = _valid_start(ctx, data.get("starts_at"))
    places = _valid_places(data.get("places"))
    contacts = _valid_contacts(ctx, data["contacts"]) if "contacts" in data else [actor["id"]]
    trip_id = next_id(ctx.state, "trip")
    trip = {"id": trip_id, "title": title, "starts_at": format_time(start), "places": places,
            "cancelled": False, "cancel_reason": None, "contacts": contacts, "signups": [],
            "reminded": [], "offered": False, "alerted": False,
            "created": format_time(ctx.now())}
    ctx.state["trips"][str(trip_id)] = trip
    record(ctx, actor, "trip_created", trip=trip, detail=f"{title}, {places} places")
    return trip


def _require_open(ctx, trip):
    if trip["cancelled"]:
        raise conflict("That trip has been cancelled.")
    if has_started(ctx, trip):
        raise conflict(CLOSED)


def update_trip(ctx, actor, trip_id, data):
    trip = get_trip(ctx, trip_id)
    _require_open(ctx, trip)
    fields = [f for f in ("title", "starts_at", "places", "contacts") if f in data]
    if not fields:
        raise bad_request("Nothing to change: give title, starts_at, places or contacts.")
    new = {}
    if "title" in data:
        new["title"] = require_text(data, "title")
    if "starts_at" in data:
        new["starts_at"] = format_time(_valid_start(ctx, data["starts_at"]))
    if "places" in data:
        new["places"] = _valid_places(data["places"])
    if "contacts" in data:
        new["contacts"] = _valid_contacts(ctx, data["contacts"])

    changes = []
    for field, label in (("title", "Title"), ("starts_at", "Start"), ("places", "Places")):
        if field in new and new[field] != trip[field]:
            old_text, new_text = trip[field], new[field]
            if field == "starts_at":
                zone = ctx.config.zone
                old_text = human_time(trip_start(trip), zone)
                new_text = human_time(parse_time(new[field]), zone)
            changes.append(f"{label}: {old_text} -> {new_text}")
    more_places = new.get("places", trip["places"]) > trip["places"]
    moved = "starts_at" in new and new["starts_at"] != trip["starts_at"]
    trip.update(new)

    if moved:
        trip["offered"] = trip["alerted"] = False
        if reminder_time(ctx, trip) > ctx.now():  # the old reminder had the wrong time
            trip["reminded"] = []
    if changes:
        notify.to_everyone_signed_up(ctx, trip, "trip_changed", changes="\n".join(changes))
    record(ctx, actor, "trip_changed", trip=trip,
           detail="; ".join(changes) or "contacts changed")
    rebalance(ctx, trip, freed=more_places or moved)
    return trip


def cancel_trip(ctx, actor, trip_id, data):
    trip = get_trip(ctx, trip_id)
    if trip["cancelled"]:
        return trip
    if has_started(ctx, trip):
        raise conflict(CLOSED)
    reason = data.get("reason")
    if reason is not None and (not isinstance(reason, str) or len(reason) > 500):
        raise bad_request("reason must be text.")
    reason = (reason or "").strip() or None
    trip["cancelled"] = True
    trip["cancel_reason"] = reason
    notify.to_everyone_signed_up(ctx, trip, "trip_cancelled",
                                 reason_line=f"Reason: {reason}\n" if reason else "")
    record(ctx, actor, "trip_cancelled", trip=trip, detail=reason or "")
    return trip


# ---- signing up and dropping out ---------------------------------------------------------

def _target(ctx, actor, data):
    """The member an action is for: the caller, or (organisers only) someone else."""
    member_id = data.get("member_id")
    if member_id is None or member_id == actor["id"]:
        return actor, False
    if not actor["organiser"]:
        raise forbidden("Only an organiser can do that for another member.")
    member = get_member(ctx, member_id) if isinstance(member_id, int) else None
    if member is None or not member["active"]:
        raise not_found("There is no such member.")
    return member, True


def _guest_name(data):
    guest = data.get("guest_name")
    if guest is None:
        return None
    if not isinstance(guest, str) or not guest.strip() or len(guest) > 100:
        raise bad_request("guest_name must be a name.")
    return guest.strip()


def signup(ctx, actor, trip_id, data):
    trip = get_trip(ctx, trip_id)
    _require_open(ctx, trip)
    member, behalf = _target(ctx, actor, data)
    guest = _guest_name(data)
    entry = find_entry(trip, member["id"])
    if entry:
        _add_guest_later(ctx, actor, trip, member, behalf, entry, guest)
        return my_status(trip, member["id"])

    needed = 2 if guest else 1
    if free_places(trip) > 0 and waiting(trip) and in_late_window(ctx, trip):
        raise conflict("A place is free, but places are being offered to the waiting list "
                       "first. Please try again if it is not taken.")
    fits = needed <= free_places(trip)
    entry = {"member_id": member["id"], "guest_name": guest,
             "status": "going" if fits else "waiting", "at": format_time(ctx.now())}
    trip["signups"].append(entry)
    if fits:
        record(ctx, actor, "signed_up", trip, member, behalf, "going")
        notify.to_member(ctx, "signed_up", member, trip, by_line=notify.by_line(actor, behalf))
    else:
        position = waiting_position(trip, member["id"])
        record(ctx, actor, "joined_waiting_list", trip, member, behalf, f"position {position}")
        notify.to_member(ctx, "waiting", member, trip, position=position,
                         by_line=notify.by_line(actor, behalf))
    return my_status(trip, member["id"])


def _add_guest_later(ctx, actor, trip, member, behalf, entry, guest):
    if guest is None:
        return  # a repeat tap: change nothing
    if entry["guest_name"]:
        if entry["guest_name"].casefold() == guest.casefold():
            return
        raise conflict("You already have a guest on this trip. Your booking is unchanged.")
    if entry["status"] == "waiting" or free_places(trip) < 1:
        raise conflict("The trip is full, so a guest cannot be added. "
                       "Your booking is unchanged.")
    if waiting(trip) and in_late_window(ctx, trip):
        raise conflict("A place is free, but places are being offered to the waiting list "
                       "first. Your booking is unchanged.")
    entry["guest_name"] = guest
    record(ctx, actor, "guest_added", trip, member, behalf, guest)
    notify.to_member(ctx, "guest_added", member, trip, guest=guest,
                     by_line=notify.by_line(actor, behalf))


def dropout(ctx, actor, trip_id, data):
    trip = get_trip(ctx, trip_id)
    _require_open(ctx, trip)
    member, behalf = _target(ctx, actor, data)
    entry = find_entry(trip, member["id"])
    if entry is None:
        return
    by = notify.by_line(actor, behalf)
    was_going = entry["status"] == "going"
    if data.get("guest_only") is True:
        if not entry["guest_name"]:
            return
        guest, entry["guest_name"] = entry["guest_name"], None
        record(ctx, actor, "guest_removed", trip, member, behalf, guest)
        notify.to_member(ctx, "guest_removed", member, trip, guest=guest, by_line=by)
        freed = was_going
    else:
        trip["signups"].remove(entry)
        record(ctx, actor, "dropped_out", trip, member, behalf,
               "had a place" if was_going else "was waiting")
        notify.to_member(ctx, "dropped_out", member, trip, by_line=by)
        freed = was_going
    if freed and in_late_window(ctx, trip):
        notify.to_contacts(ctx, trip, "organiser_notice",
                           message=f"{member['name']} has dropped out, close to the start.")
    rebalance(ctx, trip, freed=freed)


def accept(ctx, actor, trip_id, data):
    """In the late window: the first person waiting who accepts gets the free place."""
    trip = get_trip(ctx, trip_id)
    _require_open(ctx, trip)
    member, behalf = _target(ctx, actor, data)
    entry = find_entry(trip, member["id"])
    if entry is None or entry["status"] != "waiting":
        raise conflict("You are not on the waiting list for this trip.")
    if free_places(trip) < entry_size(entry):
        raise conflict("Sorry, that place has already gone to someone else." if free_places(trip) < 1
                       else "There is not yet room for you and your guest.")
    entry["status"] = "going"
    record(ctx, actor, "accepted_place", trip, member, behalf)
    notify.to_member(ctx, "promoted", member, trip)
    notify.to_contacts(ctx, trip, "organiser_notice",
                       message=f"{member['name']} accepted the free place.")
    rebalance(ctx, trip)
    return my_status(trip, member["id"])


# ---- the waiting list ----------------------------------------------------------------------

def rebalance(ctx, trip, freed=False):
    """Give free places to people waiting, or (in the late window) offer them. Safe to call
    at any time: it does nothing when there is nothing to do."""
    if trip["cancelled"] or has_started(ctx, trip):
        return
    if freed:
        trip["offered"] = False
    if waiting(trip) and free_places(trip) > 0 and not in_late_window(ctx, trip):
        for entry in waiting(trip):  # in order; skip anyone who needs more than is free
            if entry_size(entry) <= free_places(trip):
                entry["status"] = "going"
                member = ctx.state["members"][str(entry["member_id"])]
                record(ctx, None, "promoted", trip, member, detail="place freed")
                notify.to_member(ctx, "promoted", member, trip)
    if not (waiting(trip) and free_places(trip) > 0):
        trip["offered"] = trip["alerted"] = False
        return
    if in_late_window(ctx, trip) and not trip["offered"]:
        trip["offered"] = True
        record(ctx, None, "place_offered", trip, detail="offered to the waiting list")
        _offer(ctx, trip)
    hours = ctx.config.empty_place_alert_hours
    if not trip["alerted"] and trip_start(trip) - ctx.now() <= timedelta(hours=hours):
        trip["alerted"] = True
        notify.to_contacts(ctx, trip, "empty_place_alert")


def _offer(ctx, trip):
    for entry in waiting(trip):
        member = ctx.state["members"][str(entry["member_id"])]
        if member["active"]:
            notify.to_member(ctx, "offer", member, trip)


# ---- reminders -----------------------------------------------------------------------------

def reminder_time(ctx, trip):
    """`reminder_days` before the trip, at `reminder_hour` club time."""
    zone = ctx.config.zone
    day = trip_start(trip).astimezone(zone).date() - timedelta(days=ctx.config.reminder_days)
    local = datetime(day.year, day.month, day.day, ctx.config.reminder_hour, tzinfo=zone)
    return local.astimezone(UTC)


def send_reminders(ctx, trip):
    """One reminder per person per trip, to those with a place; late arrivals get theirs at once."""
    if trip["cancelled"] or has_started(ctx, trip) or ctx.now() < reminder_time(ctx, trip):
        return
    for entry in going(trip):
        member = ctx.state["members"][str(entry["member_id"])]
        if entry["member_id"] not in trip["reminded"] and member["active"]:
            trip["reminded"].append(entry["member_id"])
            notify.to_member(ctx, "reminder", member, trip)


# ---- when members or organisers leave ----------------------------------------------------

def drop_contact(ctx, member_id):
    for trip in ctx.state["trips"].values():
        if member_id in trip["contacts"]:
            trip["contacts"].remove(member_id)


def remove_from_future_trips(ctx, member):
    """A removed member loses their places on trips yet to start; the places move on."""
    for trip in ctx.state["trips"].values():
        entry = find_entry(trip, member["id"])
        if entry is None or trip["cancelled"] or has_started(ctx, trip):
            continue
        trip["signups"].remove(entry)
        record(ctx, None, "removed_from_trip", trip, member, detail="member left the club")
        rebalance(ctx, trip, freed=entry["status"] == "going")
