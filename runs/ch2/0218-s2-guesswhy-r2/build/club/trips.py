"""Trips and bookings: sign-up, waiting list, late window, changes and cancellation.

A trip's `entries` list holds one booking per member, in the order they joined. A booking is
{"member_id", "guest" (name or None), "status": "going"|"waiting"}; a booking with a guest takes two
places, and a guest never waits alone. Waiting order is the order of the list.

Rules in short:
  * Before the late window a freed place goes automatically to the first waiting booking that fits
    (bookings that need two places are passed over but keep their turn).
  * In the late window (last `late_window_hours`) nothing is handed out. Everyone waiting is emailed
    and the first to `accept` gets the place.
  * A trip may be over-full after places are reduced; nobody is ever removed automatically.
"""
from datetime import timedelta

from .clock import format_time, parse_time
from .errors import bad_request, conflict, forbidden, not_found
from .members import require_organiser

TRIP_FIELDS = {"title", "starts_at", "places", "contacts"}


# -- small questions about a trip ------------------------------------------------------------

def need(entry):
    return 2 if entry["guest"] else 1


def going(trip):
    return [e for e in trip["entries"] if e["status"] == "going"]


def waiting(trip):
    return [e for e in trip["entries"] if e["status"] == "waiting"]


def places_taken(trip):
    return sum(need(e) for e in going(trip))


def free_places(trip):
    return trip["places"] - places_taken(trip)


def find_entry(trip, member_id):
    for entry in trip["entries"]:
        if entry["member_id"] == member_id:
            return entry
    return None


def starts(trip):
    return parse_time(trip["starts_at"])


def has_started(ctx, trip):
    return ctx.clock.now() >= starts(trip)


def in_late_window(ctx, trip):
    hours = ctx.config.get("late_window_hours")
    return ctx.clock.now() >= starts(trip) - timedelta(hours=hours)


def get_trip(ctx, trip_id):
    trip = ctx.store.data["trips"].get(str(trip_id))
    if trip is None:
        raise not_found("No such trip.")
    return trip


def require_open(ctx, trip):
    if trip["cancelled"]:
        raise conflict("This trip has been cancelled.")
    if has_started(ctx, trip):
        raise conflict("This trip has started.")


def can_accept(ctx, trip, entry):
    """Could this waiting booking take a place right now (late window only)?"""
    if entry["status"] != "waiting" or trip["cancelled"] or has_started(ctx, trip):
        return False
    if not in_late_window(ctx, trip):
        return False
    free = free_places(trip)
    if free >= need(entry):
        return True
    # One place free and only member-plus-guest bookings waiting: offer it to the first of them,
    # who may take it without the guest.
    queue = waiting(trip)
    return free >= 1 and all(e["guest"] for e in queue) and queue[0] is entry


# -- how a trip is shown ---------------------------------------------------------------------

def display_name(name):
    parts = name.split()
    if len(parts) <= 1:
        return parts[0] if parts else name
    return "%s %s." % (parts[0], parts[-1][0].upper())


def my_state(ctx, trip, member_id):
    entry = find_entry(trip, member_id)
    if entry is None:
        return {"status": "none"}
    if entry["status"] == "going":
        state = {"status": "going"}
    else:
        position = waiting(trip).index(entry) + 1
        state = {"status": "offered" if can_accept(ctx, trip, entry) else "waiting",
                 "position": position}
    if entry["guest"]:
        state["guest_name"] = entry["guest"]
    return state


def trip_view(ctx, trip, viewer, detail=False):
    view = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
            "places": trip["places"], "places_taken": places_taken(trip),
            "cancelled": trip["cancelled"], "contacts": list(trip["contacts"]),
            "me": my_state(ctx, trip, viewer["id"])}
    if not detail:
        return view
    members = ctx.store.data["members"]
    if viewer["organiser"]:
        def person(entry):
            member = members[str(entry["member_id"])]
            shown = {"member_id": member["id"], "name": member["name"], "phone": member["phone"]}
            if entry["guest"]:
                shown["guest_name"] = entry["guest"]
            return shown
        view["going"] = [person(e) for e in going(trip)]
        view["waiting"] = [person(e) for e in waiting(trip)]
    elif view["me"]["status"] == "going":
        view["going"] = [display_name(members[str(e["member_id"])]["name"])
                         + (" + guest" if e["guest"] else "") for e in going(trip)]
    return view


def list_trips(ctx, viewer, include_past):
    now = ctx.clock.now()
    chosen = [t for t in ctx.store.data["trips"].values() if include_past or starts(t) > now]
    chosen.sort(key=lambda t: (starts(t), t["id"]))
    return [trip_view(ctx, t, viewer) for t in chosen]


# -- validation ------------------------------------------------------------------------------

def _check_fields(ctx, body, creating):
    unknown = sorted(set(body) - TRIP_FIELDS)
    if unknown:
        raise bad_request("Unknown field: %s." % ", ".join(unknown))
    clean = {}
    if creating or "title" in body:
        title = body.get("title")
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
            raise bad_request("title must be text of 1 to 200 characters.")
        clean["title"] = title.strip()
    if creating or "starts_at" in body:
        moment = parse_time(body.get("starts_at"))
        if moment is None:
            raise bad_request("starts_at must be an ISO 8601 time such as 2027-05-01T08:00:00Z.")
        if moment <= ctx.clock.now():
            raise bad_request("starts_at must be in the future.")
        clean["starts_at"] = format_time(moment)
    if creating or "places" in body:
        places = body.get("places")
        if type(places) is not int or places < 1 or places > 100000:
            raise bad_request("places must be a whole number of at least 1.")
        clean["places"] = places
    if "contacts" in body:
        contacts = body["contacts"]
        ok = isinstance(contacts, list) and all(type(i) is int for i in contacts)
        for member_id in (contacts if ok else []):
            member = ctx.member(member_id)
            ok = ok and member is not None and member["active"] and member["organiser"]
        if not ok:
            raise bad_request("contacts must be a list of the ids of active organisers.")
        clean["contacts"] = list(dict.fromkeys(contacts))
    return clean


# -- mail helpers ----------------------------------------------------------------------------

def _note(ctx, actor, target):
    if actor["id"] == target["id"]:
        return ""
    return "This was done for you by %s on %s." % (actor["name"], _now_text(ctx))


def _now_text(ctx):
    local = ctx.clock.now().astimezone(ctx.config.zone())
    return local.strftime("%A %d %B %Y at %H:%M")


def _mail_everyone(ctx, trip, kind, **extra):
    members = ctx.store.data["members"]
    for entry in trip["entries"]:
        member = members[str(entry["member_id"])]
        if member["active"]:
            ctx.mailer.queue(kind, member, trip, **extra)


def _tell_contacts(ctx, trip, message):
    """Close to the trip, tell the trip's contacts so they can phone people."""
    contacts = [m for m in map(ctx.member, trip["contacts"]) if m and m["active"]]
    if contacts:
        for member in contacts:
            ctx.mailer.queue("contact_notice", member, trip, message=message)
    else:
        ctx.mailer.queue_to("contact_notice", ctx.config.get("club_contact"), "club contact",
                            trip, message=message)


# -- placing people --------------------------------------------------------------------------

def settle(ctx, trip, actor, freed):
    """Pass on free places by the rules. `freed` is true when a place has just come free."""
    if trip["cancelled"] or has_started(ctx, trip):
        return
    members = ctx.store.data["members"]
    if in_late_window(ctx, trip):
        if freed and free_places(trip) > 0 and waiting(trip):
            _mail_everyone_waiting(ctx, trip)
        return
    while True:
        free = free_places(trip)
        chosen = next((e for e in waiting(trip) if need(e) <= free), None)
        if chosen is None:
            return
        chosen["status"] = "going"
        member = members[str(chosen["member_id"])]
        ctx.audit(None, "promoted", trip["id"], member["id"], "from the waiting list")
        ctx.mailer.queue("promoted", member, trip)


def _mail_everyone_waiting(ctx, trip):
    members = ctx.store.data["members"]
    for entry in waiting(trip):
        ctx.mailer.queue("late_place", members[str(entry["member_id"])], trip)


def _room_for_one_more(ctx, trip):
    if free_places(trip) < 1:
        return False
    return not (in_late_window(ctx, trip) and waiting(trip))


def create_trip(ctx, actor, body):
    clean = _check_fields(ctx, body, creating=True)
    trip_id = ctx.store.next_id("trip")
    trip = {"id": trip_id, "title": clean["title"], "starts_at": clean["starts_at"],
            "places": clean["places"], "cancelled": False, "entries": [], "reminded": {},
            "contacts": clean.get("contacts", [actor["id"]]), "created_by": actor["id"]}
    ctx.store.data["trips"][str(trip_id)] = trip
    ctx.audit(actor, "trip_created", trip_id, detail=trip["title"])
    return trip


def update_trip(ctx, actor, trip, body):
    clean = _check_fields(ctx, body, creating=False)
    require_open(ctx, trip)
    changes = []
    old_places = trip["places"]
    if "title" in clean and clean["title"] != trip["title"]:
        changes.append("The title was %r and is now %r." % (trip["title"], clean["title"]))
    if "starts_at" in clean and clean["starts_at"] != trip["starts_at"]:
        changes.append("The start was %s." % ctx.local_time_text(trip["starts_at"]))
    for field, value in clean.items():
        if value != trip[field]:
            ctx.audit(actor, "trip_changed", trip["id"], detail="%s: %s -> %s" % (
                field, trip[field], value))
            trip[field] = value
    if changes:
        _mail_everyone(ctx, trip, "changed", changes="\n".join(changes))
    settle(ctx, trip, actor, freed=trip["places"] > old_places)


def cancel_trip(ctx, actor, trip):
    if trip["cancelled"]:
        return
    if has_started(ctx, trip):
        raise conflict("This trip has started.")
    trip["cancelled"] = True
    ctx.audit(actor, "trip_cancelled", trip["id"], detail=trip["title"])
    _mail_everyone(ctx, trip, "cancelled")


# -- member actions --------------------------------------------------------------------------

def _guest_name(ctx, body):
    if "guest_name" not in body:
        return None
    name = body["guest_name"]
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
        raise bad_request("guest_name must be the guest's name (1 to 100 characters).")
    if ctx.config.get("guests_per_trip") < 1:
        raise conflict("Guests are not allowed on trips.")
    return name.strip()


def sign_up(ctx, actor, trip, target, body):
    guest = _guest_name(ctx, body)
    require_open(ctx, trip)
    entry = find_entry(trip, target["id"])
    if entry is not None:
        if guest is None or guest == entry["guest"]:
            return
        if entry["status"] == "going" and not entry["guest"] and not _room_for_one_more(ctx, trip):
            raise conflict("There is no room for a guest on this trip. Your booking is unchanged.")
        entry["guest"] = guest
        ctx.audit(actor, "guest_added", trip["id"], target["id"], guest)
        kind = "signup" if entry["status"] == "going" else "waiting"
        ctx.mailer.queue(kind, target, trip, actor_note=_note(ctx, actor, target),
                         position=my_state(ctx, trip, target["id"]).get("position", ""))
        return
    entry = {"member_id": target["id"], "guest": guest, "status": "waiting",
             "since": format_time(ctx.clock.now())}
    trip["entries"].append(entry)
    # Free places go to the queue first in the late window; otherwise a newcomer who fits takes
    # the place (everyone ahead of them in the queue could not use it).
    queue_ahead = len(waiting(trip)) > 1
    if free_places(trip) >= need(entry) and not (queue_ahead and in_late_window(ctx, trip)):
        entry["status"] = "going"
    ctx.audit(actor, "signed_up" if entry["status"] == "going" else "joined_waiting_list",
              trip["id"], target["id"], "with guest" if guest else "")
    note = _note(ctx, actor, target)
    if entry["status"] == "going":
        ctx.mailer.queue("signup", target, trip, actor_note=note)
        if in_late_window(ctx, trip):
            _tell_contacts(ctx, trip, "%s took a place." % target["name"])
    else:
        ctx.mailer.queue("waiting", target, trip, actor_note=note,
                         position=my_state(ctx, trip, target["id"])["position"])


def drop_out(ctx, actor, trip, target, guest_only):
    require_open(ctx, trip)
    entry = find_entry(trip, target["id"])
    if entry is None or (guest_only and not entry["guest"]):
        return
    was_going = entry["status"] == "going"
    late = in_late_window(ctx, trip)
    if guest_only:
        entry["guest"] = None
        ctx.audit(actor, "guest_removed", trip["id"], target["id"])
        ctx.mailer.queue("guest_removed", target, trip, actor_note=_note(ctx, actor, target))
    else:
        trip["entries"].remove(entry)
        ctx.audit(actor, "dropped_out", trip["id"], target["id"],
                  "going" if was_going else "waiting")
        if actor["id"] == target["id"]:
            ctx.mailer.queue("dropout", target, trip)
        else:
            ctx.mailer.queue("removed_by_organiser", target, trip, by=actor["name"],
                             when=_now_text(ctx))
    if was_going and late:
        _tell_contacts(ctx, trip, "%s gave up a place." % target["name"])
    settle(ctx, trip, actor, freed=was_going)


def accept(ctx, actor, trip, target):
    require_open(ctx, trip)
    entry = find_entry(trip, target["id"])
    if entry is None:
        raise conflict("You are not on this trip's waiting list.")
    if entry["status"] == "going":
        return
    if not can_accept(ctx, trip, entry):
        raise conflict("There is no place for you to accept: it may have gone to someone else, "
                       "or places are not being offered yet.")
    without_guest = need(entry) > free_places(trip)
    if without_guest:
        entry["guest"] = None
    entry["status"] = "going"
    ctx.audit(actor, "accepted_place", trip["id"], target["id"],
              "without guest" if without_guest else "")
    ctx.mailer.queue("promoted", target, trip)
    _tell_contacts(ctx, trip, "%s accepted a place." % target["name"])


def release_member(ctx, actor, member):
    """A member was switched off: free their places on future trips and pass them on."""
    for trip in ctx.store.data["trips"].values():
        if trip["cancelled"] or has_started(ctx, trip):
            continue
        entry = find_entry(trip, member["id"])
        if entry is None:
            continue
        trip["entries"].remove(entry)
        ctx.audit(actor, "dropped_out", trip["id"], member["id"], "member removed")
        settle(ctx, trip, actor, freed=entry["status"] == "going")
