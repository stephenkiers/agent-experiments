"""Trip calls: set up, change, cancel, list, and sign-up / drop-out / accept."""

from .bookings import (find, has_started, in_late_window, is_open, places_free, places_taken,
                       release, require_open, settle, size, someone_waiting_could_fit,
                       tell_contacts)
from .errors import bad_input, conflict, forbidden, not_found
from .timeutil import parse_time, to_iso
from . import validate


# ---- lookups ------------------------------------------------------------
def get_trip(ctx, params):
    trip = ctx.state["trips"].get(str(params["id"]))
    if not trip:
        raise not_found("There is no trip with that number.")
    return trip


def short_name(name):
    """'Mary O'Brien' -> 'Mary O.'; a one-word name is shown as it is."""
    parts = name.split()
    if len(parts) <= 1:
        return name.strip()
    return "%s %s." % (parts[0], parts[-1][0])


def guest_suffix(entry):
    n = len(entry["guests"])
    return "" if n == 0 else " + guest" if n == 1 else " + %d guests" % n


# ---- views --------------------------------------------------------------
def my_status(ctx, trip, member_id):
    section, entry = find(trip, member_id)
    if section == "going":
        return {"status": "going"}
    if section == "waiting":
        offered = in_late_window(ctx, trip) and size(entry) <= places_free(trip) and is_open(ctx, trip)
        return {"status": "offered" if offered else "waiting",
                "position": trip["waiting"].index(entry) + 1}
    return {"status": "none"}


def trip_view(ctx, viewer, trip, detail=False):
    view = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": places_taken(trip),
        "cancelled": trip["cancelled"],
        "started": has_started(ctx, trip),
        "contacts": [{"member_id": mid, "name": ctx.member(mid)["name"]}
                     for mid in trip["contacts"] if ctx.member(mid)],
        "me": my_status(ctx, trip, viewer["id"]),
    }
    if viewer["organiser"] and detail:
        def person(entry):
            m = ctx.member(entry["member_id"])
            return {"member_id": m["id"], "name": m["name"], "phone": m["phone"],
                    "guest_name": ", ".join(entry["guests"]) or None}
        view["going"] = [person(e) for e in trip["going"]]
        view["waiting"] = [person(e) for e in trip["waiting"]]
    elif view["me"]["status"] == "going":
        view["going"] = [{"name": short_name(ctx.member(e["member_id"])["name"]) + guest_suffix(e)}
                         for e in trip["going"]]
    return view


def list_trips(ctx, actor, params, query, body):
    include_past = query.get("include_past", [""])[0].lower() == "true"
    trips = [t for t in ctx.state["trips"].values() if include_past or not has_started(ctx, t)]
    trips.sort(key=lambda t: (t["starts_at"], t["id"]))
    return 200, {"trips": [trip_view(ctx, actor, t) for t in trips]}


def show_trip(ctx, actor, params, query, body):
    return 200, trip_view(ctx, actor, get_trip(ctx, params), detail=True)


# ---- setting trips up ---------------------------------------------------
def check_title(body):
    return validate.text(body, "title", what="The title")


def check_places(body):
    return validate.whole(body, "places", "The number of places", minimum=1)


def check_start(ctx, body):
    start = parse_time(body.get("starts_at"), "start time")
    if start <= ctx.now:
        raise bad_input("The start time must be in the future.")
    return to_iso(start)


def check_contacts(ctx, value):
    if not isinstance(value, list) or not all(validate.is_whole(v) for v in value):
        raise bad_input("The contacts must be a list of organiser member numbers.")
    for mid in value:
        m = ctx.member(mid)
        if not m or not m["active"] or not m["organiser"]:
            raise bad_input("Every contact must be a current organiser.")
    return list(dict.fromkeys(value))


def create_trip(ctx, actor, params, query, body):
    title = check_title(body)
    start = check_start(ctx, body)
    places = check_places(body)
    contacts = check_contacts(ctx, body["contacts"]) if "contacts" in body else [actor["id"]]
    state = ctx.state
    trip_id = state["next_trip"]
    state["next_trip"] += 1
    trip = {"id": trip_id, "title": title, "starts_at": start, "places": places,
            "cancelled": False, "contacts": contacts, "going": [], "waiting": [],
            "reminded": {}, "offer_open": False}
    state["trips"][str(trip_id)] = trip
    ctx.record("trip_created", actor, None, trip)
    return 201, {"id": trip_id}


def update_trip(ctx, actor, params, query, body):
    trip = get_trip(ctx, params)
    # Check everything before changing anything.
    new = {}
    if "title" in body:
        new["title"] = check_title(body)
    if "starts_at" in body:
        new["starts_at"] = check_start(ctx, body)
    if "places" in body:
        new["places"] = check_places(body)
    if "contacts" in body:
        new["contacts"] = check_contacts(ctx, body["contacts"])
    require_open(ctx, trip)

    said = []
    if new.get("title", trip["title"]) != trip["title"]:
        said.append("The title is now '%s' (it was '%s')." % (new["title"], trip["title"]))
    if new.get("starts_at", trip["starts_at"]) != trip["starts_at"]:
        said.append("The start time is now %s (it was %s)." % (
            ctx.local_text(parse_time(new["starts_at"])), ctx.mailer.trip_start(trip)))
    if new.get("places", trip["places"]) != trip["places"]:
        said.append("The number of places is now %d (it was %d)." % (new["places"], trip["places"]))
    changed = any(trip[k] != v for k, v in new.items())
    trip.update(new)
    if changed:
        ctx.record("trip_changed", actor, None, trip)
    if said:
        for entry in trip["going"] + trip["waiting"]:
            ctx.mailer.send("trip_changed", ctx.member(entry["member_id"]), trip, changes=" ".join(said))
    settle(ctx, trip)
    return 200, {}


def cancel_trip(ctx, actor, params, query, body):
    trip = get_trip(ctx, params)
    reason = validate.text(body, "reason", required=False, what="The reason")
    require_open(ctx, trip)
    trip["cancelled"] = True
    trip["offer_open"] = False
    ctx.record("trip_cancelled", actor, None, trip)
    for entry in trip["going"] + trip["waiting"]:
        ctx.mailer.send("trip_cancelled", ctx.member(entry["member_id"]), trip, reason=reason)
    return 200, {}


# ---- members taking part ------------------------------------------------
def target_member(ctx, actor, body):
    """(member the call is about, whether an organiser is acting for them)."""
    if body.get("member_id") is None:
        return actor, False
    mid = body["member_id"]
    if not validate.is_whole(mid):
        raise bad_input("The member number must be a whole number.")
    if mid == actor["id"]:
        return actor, False
    if not actor["organiser"]:
        raise forbidden("Only an organiser can sign people up or drop them out on their behalf.")
    member = ctx.member(mid)
    if not member or not member["active"]:
        raise not_found("There is no current member with that number.")
    return member, True


def place_status(ctx, trip, member):
    section, entry = find(trip, member["id"])
    if section == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": trip["waiting"].index(entry) + 1}


def signup(ctx, actor, params, query, body):
    trip = get_trip(ctx, params)
    member, by_other = target_member(ctx, actor, body)
    guest = validate.text(body, "guest_name", required=False, what="The guest's name")
    require_open(ctx, trip)
    limit = ctx.cfg["guest_limit"]
    section, entry = find(trip, member["id"])

    if entry:
        if guest is None:
            return 200, place_status(ctx, trip, member)
        if section == "waiting":
            raise conflict("This trip is full, so a guest cannot be added; your place on the waiting list is unchanged.")
        if len(entry["guests"]) >= limit:
            raise conflict("A member may bring at most %d guest%s on a trip." % (limit, "" if limit == 1 else "s"))
        if places_free(trip) < 1:
            raise conflict("This trip is full, so a guest cannot be added; your booking is unchanged.")
        entry["guests"].append(guest)
        ctx.record("guest_added", actor, member, trip)
        notify_booking(ctx, trip, member, by_other, "signup", guest,
                       "%s's booking now includes a guest." % member["name"])
        tell_contacts(ctx, trip, "%s added a guest to their place." % member["name"])
        return 200, {"status": "going"}

    if guest is not None and limit < 1:
        raise conflict("This club does not allow guests on trips.")
    need = 1 + (guest is not None)
    free = places_free(trip)
    late = in_late_window(ctx, trip)
    if late and free > 0 and someone_waiting_could_fit(trip):
        raise conflict("A place is free but it is being offered to the people on the waiting list first, "
                       "so it cannot be taken by a new sign-up.")
    entry = {"member_id": member["id"], "guests": [guest] if guest else []}
    if need <= free:
        trip["going"].append(entry)
        ctx.record("signup", actor, member, trip)
        notify_booking(ctx, trip, member, by_other, "signup", guest,
                       "You have been signed up and have a place.")
        tell_contacts(ctx, trip, "%s took a free place." % member["name"])
        return 200, {"status": "going"}
    trip["waiting"].append(entry)
    position = len(trip["waiting"])
    ctx.record("waiting", actor, member, trip)
    notify_booking(ctx, trip, member, by_other, "waiting", guest,
                   "You have been put on the waiting list at position %d." % position, position)
    return 200, {"status": "waiting", "position": position}


def notify_booking(ctx, trip, member, by_other, kind, guest, organiser_text, position=None):
    """Confirm to the member; if an organiser did it for them, say so instead."""
    if by_other:
        ctx.mailer.send("organiser_action", member, trip, changes=organiser_text, guest_name=guest)
    else:
        ctx.mailer.send(kind, member, trip, guest_name=guest, position=position)


def dropout(ctx, actor, params, query, body):
    trip = get_trip(ctx, params)
    member, by_other = target_member(ctx, actor, body)
    guest_only = validate.boolean(body, "guest", "The guest flag") is True
    require_open(ctx, trip)
    section, entry = find(trip, member["id"])
    if not entry or (guest_only and not entry["guests"]):
        return 200, {}
    if guest_only:
        entry["guests"].pop()
        ctx.record("guest_removed", actor, member, trip)
        said = "The guest has been removed from your booking; you keep your place."
        organiser_said = "An organiser removed your guest from the trip; you keep your place."
        notice = "%s removed their guest." % member["name"]
    else:
        release(ctx, trip, member["id"])
        ctx.record("dropout", actor, member, trip)
        said = "You have dropped out of the trip."
        organiser_said = "An organiser has dropped you out of the trip."
        notice = "%s dropped out." % member["name"]
    ctx.mailer.send("organiser_action" if by_other else "dropout", member, trip,
                    changes=organiser_said if by_other else said)
    if section == "going":
        tell_contacts(ctx, trip, notice)
    settle(ctx, trip)
    return 200, {}


def accept(ctx, actor, params, query, body):
    trip = get_trip(ctx, params)
    require_open(ctx, trip)
    section, entry = find(trip, actor["id"])
    if section != "waiting":
        raise conflict("You are not on the waiting list for this trip.")
    if not in_late_window(ctx, trip):
        raise conflict("Places are only offered to be accepted in the last %d hours before a trip; "
                       "until then you will be given a place automatically." % ctx.cfg["late_window_hours"])
    if size(entry) > places_free(trip):
        raise conflict("Sorry, there is no longer room for you on this trip; you keep your place on the waiting list.")
    trip["waiting"].remove(entry)
    trip["going"].append(entry)
    ctx.record("accept", actor, actor, trip)
    ctx.mailer.send("signup", actor, trip, guest_name=", ".join(entry["guests"]))
    tell_contacts(ctx, trip, "%s accepted a free place." % actor["name"])
    settle(ctx, trip)
    return 200, {"status": "going"}
