"""What each person is allowed to see."""

from . import trips
from .clock import parse_time


def member_record(member):
    return {k: member[k] for k in ("id", "email", "name", "phone", "organiser")}


def short_name(name):
    """'Mary Olsen' becomes 'Mary O.'"""
    parts = name.split()
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0].upper()}."


def _person(tx, booking):
    member = tx.state["members"][str(booking["member_id"])]
    person = {"member_id": member["id"], "name": member["name"], "phone": member["phone"]}
    if booking["guest_name"]:
        person["guest_name"] = booking["guest_name"]
    return person


def _me(tx, trip, viewer):
    booking = trips.find_booking(trip, viewer["id"])
    if not booking:
        return {"status": "none"}
    if trips.is_offered(tx, trip, booking):
        me = {"status": "offered"}
    else:
        me = trips.booking_status(trip, booking)
    if booking["guest_name"]:
        me["guest_name"] = booking["guest_name"]
    return me


def summary(tx, trip, viewer):
    local = parse_time(trip["starts_at"]).astimezone(tx.config.timezone)
    contacts = [tx.state["members"][str(i)] for i in trip["contacts"]]
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "starts_at_local": f"{local:%Y-%m-%d %H:%M}",
        "timezone": tx.config.timezone.key,
        "places": trip["places"],
        "places_taken": trips.places_taken(trip),
        "details": trip["details"],
        "cancelled": trip["cancelled"],
        "contacts": [{"member_id": m["id"], "name": m["name"]} for m in contacts if m["active"]],
        "me": _me(tx, trip, viewer),
    }


def detail(tx, trip, viewer):
    view = summary(tx, trip, viewer)
    going = [b for b in trip["bookings"] if b["status"] == "going"]
    if viewer["organiser"]:
        view["going"] = [_person(tx, b) for b in going]
        view["waiting"] = [_person(tx, b) for b in trips.waiting_list(trip)]
        view["history"] = trip["history"]
    elif view["me"]["status"] == "going":
        view["going"] = [short_name(tx.state["members"][str(b["member_id"])]["name"])
                         for b in going if b["member_id"] != viewer["id"]]
    return view


def trip_list(tx, viewer, include_past):
    """Soonest first. Cancelled trips stay in; started trips only on request."""
    chosen = [t for t in tx.state["trips"].values()
              if include_past or not trips.has_started(tx, t)]
    chosen.sort(key=lambda t: (parse_time(t["starts_at"]), t["id"]))
    return [summary(tx, t, viewer) for t in chosen]
