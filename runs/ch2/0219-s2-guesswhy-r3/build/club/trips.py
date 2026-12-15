"""Trips: creating and changing them, sign-ups, the waiting list, and reminders.

A trip's `signups` holds one entry per member: {member_id, guest_name, status, order, reminded_for}.
`status` is "going" or "waiting"; `order` is the place in the queue (lower is earlier); an entry
needs two places if it has a guest. `reminded_for` is the start time the reminder was sent for, so
a reminder goes exactly once per start time.

The rules that matter most:
- A freed place goes to the first waiting entry it fits; an entry that needs two places while only
  one is free is passed over but keeps its position.
- In the last `late_window_hours` nothing is handed out automatically: everyone waiting is emailed
  and the first to accept gets the place.
- A trip with more people than places (places were lowered) hands out nothing until it is below.
"""
from datetime import datetime, timedelta

from .clock import UTC, format_time, parse_time_field, parse_time
from .errors import bad_request, conflict, forbidden


# -- small helpers -----------------------------------------------------------------------------

def starts_at(trip):
    return parse_time(trip["starts_at"])


def has_started(club, trip):
    return club.now() >= starts_at(trip)


def in_late_window(club, trip):
    return club.now() >= starts_at(trip) - timedelta(hours=club.config.late_window_hours)


def needs(entry):
    return 2 if entry["guest_name"] else 1


def entry_for(trip, member_id):
    return next((e for e in trip["signups"] if e["member_id"] == member_id), None)


def going(trip):
    return sorted((e for e in trip["signups"] if e["status"] == "going"), key=lambda e: e["order"])


def waiting(trip):
    return sorted((e for e in trip["signups"] if e["status"] == "waiting"), key=lambda e: e["order"])


def places_taken(trip):
    return sum(needs(e) for e in going(trip))


def free_places(trip):
    return trip["places"] - places_taken(trip)


def _enqueue(trip, entry):
    trip["next_order"] += 1
    entry["order"] = trip["next_order"]


def _guest_line(entry):
    return f" You are bringing a guest ({entry['guest_name']})." if entry["guest_name"] else ""


def _member(club, entry):
    return club.member(entry["member_id"])


def _open_trip(club, trip):
    """Refuse (with a plain message) anything on a trip that is cancelled or has started."""
    if trip["cancelled"]:
        raise conflict("This trip has been cancelled.")
    if has_started(club, trip):
        raise conflict("This trip has already started.")


def _actor_target(club, actor, body):
    """The member an action is for: the caller, or someone else if the caller is an organiser."""
    member_id = body.get("member_id", actor["id"])
    if isinstance(member_id, bool) or not isinstance(member_id, int):
        raise bad_request("member_id must be a member's number.")
    if member_id != actor["id"]:
        if not actor["organiser"]:
            raise forbidden("Only organisers can do this for another member.")
        target = club.member(member_id)
        if not target["active"]:
            raise conflict("That member has been removed from the club.")
        return target
    return actor


def _on_behalf_note(actor, target):
    return "" if actor["id"] == target["id"] else "An organiser did this for you."


# -- reminders -----------------------------------------------------------------------------------

def reminder_time(club, trip):
    zone = club.config.zone
    day = starts_at(trip).astimezone(zone).date() - timedelta(days=club.config.reminder_days)
    return datetime(day.year, day.month, day.day, club.config.reminder_hour, tzinfo=zone).astimezone(UTC)


def send_due_reminders(club, trip):
    """Send each going member the one reminder for this start time, once it is due. True if any went."""
    if trip["cancelled"] or has_started(club, trip) or club.now() < reminder_time(club, trip):
        return False
    sent = False
    for entry in going(trip):
        if entry["reminded_for"] != trip["starts_at"] and _member(club, entry)["active"]:
            club.mail_member("reminder", _member(club, entry), trip,
                             guest_line=_guest_line(entry))
            entry["reminded_for"] = trip["starts_at"]
            sent = True
    return sent


def send_all_due_reminders(club):
    sent = [send_due_reminders(club, t) for t in club.data["trips"].values()]
    if any(sent):
        club.mark()
    return any(sent)


# -- giving out places -----------------------------------------------------------------------------

def _give_place(club, trip, entry, actor=None, action="promoted"):
    entry["status"] = "going"
    member = _member(club, entry)
    club.audit(actor, action, trip_id=trip["id"], member_id=member["id"])
    club.mail_member("promoted", member, trip, guest_line=_guest_line(entry))
    for contact in trip["contacts"]:
        club.mail_member("contact_promoted", club.member(contact), trip, who=member["name"],
                         phone=member["phone"] or "no phone number",
                         guest_line=_guest_line(entry) and " They are bringing a guest.")


def rebalance(club, trip, freed=0):
    """Hand out free places by the club's rules (call after anything that may free a place).

    `freed` is how many places the change just freed; in the late window it decides whether
    the waiting list is emailed (so nobody is emailed again for places that were already announced).
    """
    if trip["cancelled"] or has_started(club, trip):
        return
    free = free_places(trip)
    if free <= 0:
        return
    if in_late_window(club, trip):
        if freed <= 0:
            return
        for entry in waiting(trip):
            club.mail_member("place_free", _member(club, entry), trip, free=free, needed=needs(entry))
        return
    for entry in waiting(trip):
        if needs(entry) <= free:
            _give_place(club, trip, entry)
            free -= needs(entry)


def _finish(club, trip):
    send_due_reminders(club, trip)


# -- views -----------------------------------------------------------------------------------------

def short_name(name):
    parts = name.split()
    return parts[0] if len(parts) <= 1 else f"{parts[0]} {parts[-1][0].upper()}."


def _person(club, entry):
    member = _member(club, entry)
    return {"member_id": member["id"], "name": member["name"], "phone": member["phone"],
            "guest_name": entry["guest_name"]}


def view(club, trip, viewer, detail):
    out = {k: trip[k] for k in ("id", "title", "starts_at", "places", "cancelled", "contacts")}
    out["places_taken"] = places_taken(trip)
    mine = entry_for(trip, viewer["id"])
    out["status"] = mine["status"] if mine else None
    if mine and mine["status"] == "waiting":
        out["position"] = waiting(trip).index(mine) + 1
    if mine:
        out["guest_name"] = mine["guest_name"]
    if detail and viewer["organiser"]:
        out["going"] = [_person(club, e) for e in going(trip)]
        out["waiting"] = [_person(club, e) for e in waiting(trip)]
    elif detail and mine and mine["status"] == "going":
        out["going"] = [short_name(_member(club, e)["name"]) + (" + guest" if e["guest_name"] else "")
                        for e in going(trip) if e is not mine]
    return out


def list_trips(club, viewer, query):
    include_past = query.get("include_past", [""])[0].lower() == "true"
    chosen = [t for t in club.data["trips"].values() if include_past or not has_started(club, t)]
    chosen.sort(key=lambda t: (starts_at(t), t["id"]))
    return {"trips": [view(club, t, viewer, detail=False) for t in chosen]}


def get_trip(club, viewer, trip_id):
    return view(club, club.trip(trip_id), viewer, detail=True)


# -- organiser actions -----------------------------------------------------------------------------

def _title(value):
    if not isinstance(value, str) or not value.strip():
        raise bad_request("title must be non-empty text.")
    return value.strip()


def _places(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise bad_request("places must be a whole number, at least 1.")
    return value


def _future_start(club, value):
    moment = parse_time_field(value, "starts_at")
    if moment <= club.now():
        raise bad_request("starts_at must be in the future.")
    return format_time(moment)


def _contacts(club, value):
    """A list of organisers, given as member numbers (or email addresses)."""
    if not isinstance(value, list):
        raise bad_request("contacts must be a list of organisers.")
    ids = []
    for item in value:
        if isinstance(item, str):
            member = club.find_member_by_email(item)
        elif isinstance(item, int) and not isinstance(item, bool):
            member = club.data["members"].get(str(item))
        else:
            member = None
        if not member or not member["active"] or not member["organiser"]:
            raise bad_request("Every contact must be an organiser.")
        if member["id"] not in ids:
            ids.append(member["id"])
    return ids


def create(club, actor, body):
    title = _title(body.get("title"))
    places = _places(body.get("places"))
    start = _future_start(club, body.get("starts_at"))
    trip_id = club.store.next_id("trip")
    club.data["trips"][str(trip_id)] = {
        "id": trip_id, "title": title, "starts_at": start, "places": places, "cancelled": False,
        "contacts": [actor["id"]], "created_by": actor["id"], "next_order": 0, "signups": []}
    club.audit(actor, "trip_created", trip_id=trip_id, title=title, starts_at=start, places=places)
    return {"id": trip_id}


def update(club, actor, trip_id, body):
    trip = club.trip(trip_id)
    _open_trip(club, trip)
    changes = {}
    if "title" in body:
        changes["title"] = _title(body["title"])
    if "starts_at" in body:
        changes["starts_at"] = _future_start(club, body["starts_at"])
    if "places" in body:
        changes["places"] = _places(body["places"])
    if "contacts" in body:
        changes["contacts"] = _contacts(club, body["contacts"])
    if not changes:
        raise bad_request("Nothing to change: give title, starts_at, places or contacts.")
    changes = {k: v for k, v in changes.items() if trip[k] != v}
    before = {k: trip[k] for k in changes}
    trip.update(changes)
    club.audit(actor, "trip_changed", trip_id=trip["id"], before=before, after=changes)
    if "title" in changes or "starts_at" in changes:
        for entry in going(trip) + waiting(trip):
            club.mail_member("trip_changed", _member(club, entry), trip)
    # more places, or a start that left the late window, may let waiting people in
    rebalance(club, trip, freed=max(0, trip["places"] - before.get("places", trip["places"])))
    _finish(club, trip)
    return {}


def cancel(club, actor, trip_id, body):
    trip = club.trip(trip_id)
    _open_trip(club, trip)
    reason = body.get("reason")
    if reason is not None and not isinstance(reason, str):
        raise bad_request("reason must be text.")
    trip["cancelled"] = True
    club.audit(actor, "trip_cancelled", trip_id=trip["id"], reason=reason)
    line = f" Reason: {reason.strip()}" if reason and reason.strip() else ""
    for entry in going(trip) + waiting(trip):
        club.mail_member("cancelled", _member(club, entry), trip, reason_line=line)
    return {}


# -- member actions --------------------------------------------------------------------------------

def _status(trip, entry):
    if entry["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": waiting(trip).index(entry) + 1}


def _guest(body):
    guest = body.get("guest_name")
    if guest is None:
        return None
    if not isinstance(guest, str):
        raise bad_request("guest_name must be text.")
    return guest.strip() or None


def signup(club, actor, trip_id, body):
    target = _actor_target(club, actor, body)
    trip = club.trip(trip_id)
    _open_trip(club, trip)
    guest = _guest(body)
    entry = entry_for(trip, target["id"])
    note = _on_behalf_note(actor, target)
    late_queue = in_late_window(club, trip) and bool(waiting(trip))  # places are held for the list

    if entry is None:
        entry = {"member_id": target["id"], "guest_name": guest, "status": "waiting",
                 "order": 0, "reminded_for": None}
        _enqueue(trip, entry)
        if needs(entry) <= free_places(trip) and not late_queue:
            entry["status"] = "going"
        trip["signups"].append(entry)
        club.audit(actor, "signup", trip_id=trip["id"], member_id=target["id"],
                   status=entry["status"], guest=bool(guest))
        if entry["status"] == "going":
            club.mail_member("signed_up", target, trip, guest_line=_guest_line(entry), note=note)
        else:
            club.mail_member("waitlisted", target, trip, position=waiting(trip).index(entry) + 1,
                             guest_line=_guest_line(entry), note=note)
    elif guest and guest != entry["guest_name"]:
        _change_guest(club, actor, trip, entry, target, guest, late_queue, note)
    _finish(club, trip)
    return _status(trip, entry)


def _change_guest(club, actor, trip, entry, target, guest, late_queue, note):
    had_guest = bool(entry["guest_name"])
    if not had_guest and entry["status"] == "going":
        if free_places(trip) < 1 or late_queue:
            raise conflict("There is no room for a guest on this trip. Your booking has not changed.")
    entry["guest_name"] = guest
    club.audit(actor, "guest_added" if not had_guest else "guest_renamed",
               trip_id=trip["id"], member_id=target["id"])
    if not had_guest:
        line = ("You are still on the waiting list, now needing two places, and keep your position."
                if entry["status"] == "waiting" else "Your guest now has a place too.")
        club.mail_member("booking_changed", target, trip, status_line=line,
                         guest_line=_guest_line(entry), note=note)


def dropout(club, actor, trip_id, body):
    target = _actor_target(club, actor, body)
    trip = club.trip(trip_id)
    _open_trip(club, trip)
    entry = entry_for(trip, target["id"])
    if entry is None:
        return {"status": "not_going"}
    note = _on_behalf_note(actor, target)
    if body.get("guest_only") is True:
        if not entry["guest_name"]:
            return _status(trip, entry)
        freed = 1 if entry["status"] == "going" else 0
        entry["guest_name"] = None
        club.audit(actor, "guest_dropout", trip_id=trip["id"], member_id=target["id"])
        club.mail_member("booking_changed", target, trip, status_line="Your guest has been removed.",
                         note=note)
        result = _status(trip, entry)
    else:
        freed = needs(entry) if entry["status"] == "going" else 0
        guest = entry["guest_name"]
        trip["signups"].remove(entry)
        club.audit(actor, "dropout", trip_id=trip["id"], member_id=target["id"], was=entry["status"])
        club.mail_member("dropped_out", target, trip, note=note)
        result = {"status": "not_going"}
        if freed and in_late_window(club, trip):
            for contact in trip["contacts"]:
                club.mail_member("contact_dropout", club.member(contact), trip, who=target["name"],
                                 phone=target["phone"] or "no phone number",
                                 hours=club.config.late_window_hours,
                                 guest_line=" Their guest has dropped out too." if guest else "")
    rebalance(club, trip, freed)
    return result


def accept(club, actor, trip_id, body):
    """Take a place freed in the late window: the first waiting member to ask gets it."""
    target = _actor_target(club, actor, body)
    trip = club.trip(trip_id)
    _open_trip(club, trip)
    entry = entry_for(trip, target["id"])
    if entry is None or entry["status"] != "waiting":
        raise conflict("You are not on the waiting list for this trip.")
    free = free_places(trip)
    if free < 1:
        raise conflict("Sorry, no place is free: someone else was quicker.")
    if free < needs(entry):
        raise conflict("You need two places (you and your guest) and only one is free.")
    _give_place(club, trip, entry, actor=actor, action="accepted_place")
    _finish(club, trip)
    return _status(trip, entry)


# -- members leaving ---------------------------------------------------------------------------------

def remove_contact(club, member_id):
    for trip in club.data["trips"].values():
        if member_id in trip["contacts"]:
            trip["contacts"].remove(member_id)


def drop_from_future_trips(club, actor, member):
    """A removed member loses their places on trips that have not started; others move up."""
    for trip in club.data["trips"].values():
        entry = entry_for(trip, member["id"])
        if entry is None or trip["cancelled"] or has_started(club, trip):
            continue
        freed = needs(entry) if entry["status"] == "going" else 0
        trip["signups"].remove(entry)
        club.audit(actor, "dropout", trip_id=trip["id"], member_id=member["id"],
                   was=entry["status"], reason="member removed")
        rebalance(club, trip, freed)
