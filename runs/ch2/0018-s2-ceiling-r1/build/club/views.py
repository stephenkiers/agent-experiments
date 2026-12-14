"""What each kind of person is shown. Phone numbers and full names are for organisers."""

from . import people, places, trips


def _summary(config, trip):
    return {"id": trip["id"], "title": trip["title"],
              "starts_at": config.show(places.starts_at(trip)),
              "places": trip["places"], "places_taken": places.places_taken(trip),
              "cancelled": trip["cancelled"]}


def listing(app, state, now, actor, query):
    """Soonest first. Trips that have started are left out unless asked for."""
    include_past = query.get("include_past", [""])[0].lower() in ("1", "true", "yes")
    chosen = [t for t in state["trips"].values()
              if include_past or not places.has_started(t, now)]
    chosen.sort(key=lambda t: (places.starts_at(t), t["id"]))
    return 200, {"trips": [_summary(app.config, t) for t in chosen]}


def _me(config, trip, booking, now):
    if booking is None:
        return {"status": "none"}
    if booking["status"] == places.GOING:
        return {"status": places.GOING}
    if places.is_offered(config, trip, booking, now):
        return {"status": "offered"}
    return {"status": places.WAITING,
            "position": places.waiting(trip).index(booking) + 1}


def _contact_details(state, booking):
    member = people.get(state, booking["member_id"])
    entry = {"member_id": member["id"], "name": member["name"], "phone": member["phone"]}
    if booking["guest_name"]:
        entry["guest_name"] = booking["guest_name"]
    return entry


def _other_walkers(state, trip, viewer_id):
    """The first names and initials of everyone else going, guests included."""
    names = []
    for booking in places.going(trip):
        if booking["member_id"] == viewer_id:
            continue
        names.append(people.get(state, booking["member_id"])["name"])
        if booking["guest_name"]:
            names.append(booking["guest_name"])
    return [{"name": people.short_name(name)} for name in names]


def detail(app, state, now, actor, trip_id):
    trip = trips.get(state, trip_id)
    booking = places.booking_for(trip, actor["id"])
    result = _summary(app.config, trip)
    result["me"] = _me(app.config, trip, booking, now)
    if actor["organiser"]:
        result["contacts"] = list(trip["contacts"])
        result["going"] = [_contact_details(state, b) for b in places.going(trip)]
        result["waiting"] = [_contact_details(state, b) for b in places.waiting(trip)]
    elif booking and booking["status"] == places.GOING:
        result["going"] = _other_walkers(state, trip, actor["id"])
    return 200, result
