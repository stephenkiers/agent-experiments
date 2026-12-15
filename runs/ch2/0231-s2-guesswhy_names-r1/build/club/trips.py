"""Trips, sign-ups, the waiting list, the late window and reminders.

A trip holds two ordered lists of bookings, `going` and `waiting`. A booking is a
member plus their guests; it takes 1 + len(guests) places and is never split.

Rules that matter (see ANSWERS.md):
- Outside the late window a freed place goes to the first waiting booking that fits
  (a booking that needs more room is passed over but keeps its turn).
- In the late window (last `late_window_hours` before the start) nothing is handed
  out automatically: everyone waiting is mailed and the first to ask gets the place.
- Lowering `places` below the number taken leaves everyone in place (over-full).
"""

from datetime import datetime, timedelta

from .clock import format_time, parse_time
from .errors import bad_request, conflict, forbidden, not_found

LATE_TAKEN_NOTE = "late_announced"


def short_name(full_name):
    """'Mary O'Brien' -> 'Mary O.' (first name and last initial)."""
    parts = full_name.split()
    if len(parts) < 2:
        return full_name
    return f"{parts[0]} {parts[-1][0]}."


def need(booking):
    return 1 + len(booking["guests"])


class TripService:
    def __init__(self, ctx):
        self.ctx = ctx

    # -- small helpers ------------------------------------------------------

    @property
    def _trips(self):
        return self.ctx.data["trips"]

    def _trip(self, trip_id):
        trip = self._trips.get(str(trip_id))
        if trip is None:
            raise not_found("There is no trip with that id.")
        return trip

    def _now(self):
        return self.ctx.clock.now()

    def _starts(self, trip):
        return parse_time(trip["starts_at"])

    def has_started(self, trip):
        return self._now() >= self._starts(trip)

    def is_late(self, trip):
        return self._now() >= self._starts(trip) - timedelta(hours=self.ctx.config.late_window_hours)

    @staticmethod
    def taken(trip):
        return sum(need(b) for b in trip["going"])

    def free(self, trip):
        return max(0, trip["places"] - self.taken(trip))

    @staticmethod
    def _find(trip, member_id):
        for name in ("going", "waiting"):
            for booking in trip[name]:
                if booking["member_id"] == member_id:
                    return name, booking
        return None, None

    def _open_trip(self, trip_id):
        """A trip that can still change: not cancelled, not started."""
        trip = self._trip(trip_id)
        if trip["cancelled"]:
            raise conflict("This trip has been cancelled.")
        if self.has_started(trip):
            raise conflict("This trip has already started.")
        return trip

    def _active_member(self, member_id):
        member = self.ctx.member(member_id)
        if not member["active"]:
            raise conflict("That person is no longer a member of the club.")
        return member

    def _target(self, actor, body):
        """The member an action is for: the caller, or whoever an organiser names."""
        member_id = body.get("member_id")
        if member_id is None or member_id == actor["id"]:
            return actor
        if isinstance(member_id, bool) or not isinstance(member_id, int):
            raise bad_request("The member_id must be a member's id number.")
        if not actor["organiser"]:
            raise forbidden("Only an organiser can do this for someone else.")
        return self._active_member(member_id)

    def _guest(self, body):
        name = body.get("guest_name")
        if name is None:
            return None
        if not isinstance(name, str) or not name.strip() or len(name) > 100:
            raise bad_request("The guest_name must be a name of up to 100 characters.")
        if self.ctx.config.guest_limit < 1:
            raise conflict("Guests are not allowed on trips.")
        return name.strip()

    # -- mail ---------------------------------------------------------------

    def _contacts(self, trip):
        found = [self.ctx.data["members"].get(str(i)) for i in trip["contacts"]]
        return [m for m in found if m and m["active"] and m["organiser"]]

    def _club_time(self, text):
        return parse_time(text).astimezone(self.ctx.config.timezone).strftime("%a %d %b %Y at %H:%M")

    def _fields(self, trip, member, **extra):
        contacts = self._contacts(trip)
        people = ", ".join(f"{m['name']} <{m['email']}>" for m in contacts)
        return {
            "name": member["name"], "title": trip["title"],
            "starts_at": self._club_time(trip["starts_at"]),
            "contacts": people or self.ctx.config.club_contact, **extra,
        }

    def _mail(self, kind, trip, member, **extra):
        reply_to = [m["email"] for m in self._contacts(trip)] or [self.ctx.config.club_contact]
        self.ctx.mailer.queue(kind, member["email"], self._fields(trip, member, **extra), reply_to)

    def _everyone_on(self, trip):
        ids = [b["member_id"] for b in trip["going"] + trip["waiting"]]
        return [self.ctx.data["members"][str(i)] for i in ids]

    def _tell_member(self, kind, trip, member, actor, action, **extra):
        """Confirm to the member; if an organiser acted for them, say so instead."""
        if actor["id"] == member["id"]:
            self._mail(kind, trip, member, **extra)
        else:
            self._mail("organiser_action", trip, member, organiser=actor["name"], action=action)

    # -- views --------------------------------------------------------------

    def _my_state(self, trip, member):
        where, booking = self._find(trip, member["id"])
        if booking is None:
            return {"status": "none"}
        state = {"status": "going" if where == "going" else "waiting"}
        if where == "waiting":
            state["position"] = trip["waiting"].index(booking) + 1
            if self.is_late(trip) and need(booking) <= self.free(trip):
                state["status"] = "offered"
        if booking["guests"]:
            state["guest_name"] = booking["guests"][0]
            state["guests"] = list(booking["guests"])
        return state

    def _organiser_entry(self, booking):
        member = self.ctx.data["members"][str(booking["member_id"])]
        return {
            "member_id": member["id"], "name": member["name"], "phone": member["phone"],
            "guest_name": booking["guests"][0] if booking["guests"] else None,
            "guests": list(booking["guests"]),
        }

    def view(self, trip, viewer, detail):
        members = self.ctx.data["members"]
        out = {
            "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
            "places": trip["places"], "places_taken": self.taken(trip),
            "cancelled": trip["cancelled"],
            "contacts": [{"member_id": m["id"], "name": m["name"]} for m in self._contacts(trip)],
            "me": self._my_state(trip, viewer),
        }
        if detail and viewer["organiser"]:
            out["going"] = [self._organiser_entry(b) for b in trip["going"]]
            out["waiting"] = [self._organiser_entry(b) for b in trip["waiting"]]
        elif detail and out["me"]["status"] == "going":
            out["going"] = [
                {"name": short_name(members[str(b["member_id"])]["name"])
                 + (" + guest" if len(b["guests"]) == 1 else f" + {len(b['guests'])} guests" if b["guests"] else "")}
                for b in trip["going"]
            ]
        return out

    def list(self, viewer, include_past):
        now = self._now()
        trips = [t for t in self._trips.values() if include_past or self._starts(t) > now]
        trips.sort(key=lambda t: (t["starts_at"], t["id"]))
        return [self.view(t, viewer, detail=False) for t in trips]

    def get(self, viewer, trip_id):
        return self.view(self._trip(trip_id), viewer, detail=True)

    # -- trip set-up --------------------------------------------------------

    @staticmethod
    def _title(value):
        if not isinstance(value, str) or not value.strip() or len(value) > 200:
            raise bad_request("The title must be text of 1 to 200 characters.")
        return value.strip()

    @staticmethod
    def _places(value):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise bad_request("The places must be a whole number of at least 1.")
        return value

    def _starts_at(self, value):
        try:
            moment = parse_time(value)
        except (ValueError, TypeError):
            raise bad_request("The starts_at must be a date and time like 2027-05-01T08:00:00Z.")
        if moment <= self._now():
            raise bad_request("The starts_at must be in the future.")
        return format_time(moment)

    def _contact_ids(self, value):
        if not isinstance(value, list):
            raise bad_request("The contacts must be a list of organiser member ids.")
        ids = []
        for item in value:
            member = self.ctx.data["members"].get(str(item)) if isinstance(item, int) and not isinstance(item, bool) else None
            if not member or not member["active"] or not member["organiser"]:
                raise bad_request("The contacts must all be organisers of the club.")
            if member["id"] not in ids:
                ids.append(member["id"])
        return ids

    def create(self, actor, body):
        title = self._title(body.get("title"))
        starts_at = self._starts_at(body.get("starts_at"))
        places = self._places(body.get("places"))
        contacts = self._contact_ids(body["contacts"]) if "contacts" in body else [actor["id"]]
        trip_id = self.ctx.store.next_id("trip")
        self._trips[str(trip_id)] = {
            "id": trip_id, "title": title, "starts_at": starts_at, "places": places,
            "cancelled": False, "cancel_reason": None, "contacts": contacts,
            "going": [], "waiting": [], "reminded": {}, LATE_TAKEN_NOTE: False,
        }
        self.ctx.record("trip_created", by=actor, trip_id=trip_id)
        return trip_id

    def change(self, actor, trip_id, body):
        trip = self._open_trip(trip_id)
        title = self._title(body["title"]) if "title" in body else None
        starts_at = self._starts_at(body["starts_at"]) if "starts_at" in body else None
        places = self._places(body["places"]) if "places" in body else None
        contacts = self._contact_ids(body["contacts"]) if "contacts" in body else None

        free_before = self.free(trip)
        old_title, old_starts_at = trip["title"], trip["starts_at"]
        for field, value in (("title", title), ("starts_at", starts_at),
                             ("places", places), ("contacts", contacts)):
            if value is not None:
                trip[field] = value
        details_changed = trip["title"] != old_title or trip["starts_at"] != old_starts_at
        self.ctx.record("trip_changed", by=actor, trip_id=trip["id"])
        if details_changed:
            for member in self._everyone_on(trip):
                self._mail("trip_changed", trip, member, old_title=old_title,
                           old_starts_at=self._club_time(old_starts_at))
        self._settle(trip, free_before)
        return self.view(trip, actor, detail=True)

    def cancel(self, actor, trip_id, body):
        trip = self._open_trip(trip_id)
        reason = body.get("reason")
        if reason is not None and not isinstance(reason, str):
            raise bad_request("The reason must be text.")
        reason = (reason or "").strip()
        trip["cancelled"] = True
        trip["cancel_reason"] = reason or None
        self.ctx.record("trip_cancelled", by=actor, trip_id=trip["id"])
        for member in self._everyone_on(trip):
            self._mail("cancelled", trip, member, reason=f"Reason: {reason}" if reason else "")
        return self.view(trip, actor, detail=True)

    # -- sign-up and drop-out -----------------------------------------------

    def signup(self, actor, trip_id, body):
        trip = self._open_trip(trip_id)
        member = self._target(actor, body)
        guest = self._guest(body)
        where, booking = self._find(trip, member["id"])
        free_before = self.free(trip)
        limit = self.ctx.config.guest_limit
        took_places = False

        if booking is None:
            booking = {"member_id": member["id"], "guests": [guest] if guest else []}
            if need(booking) <= self.free(trip):
                trip["going"].append(booking)
                took_places = True
                self._log_and_confirm("signup", "signed you up for", "signup", trip, member, actor)
            else:
                trip["waiting"].append(booking)
                self.ctx.record("waiting", by=actor, member=member, trip_id=trip["id"])
                self._tell_member("waiting", trip, member, actor, "put you on the waiting list for",
                                  position=len(trip["waiting"]))
        else:
            if guest and guest.lower() not in (g.lower() for g in booking["guests"]):
                if len(booking["guests"]) >= limit:
                    raise conflict("You can't bring any more guests on this trip.")
                if where == "going" and self.free(trip) < 1:
                    raise conflict("The trip is full, so there is no room to add a guest. Your booking is unchanged.")
                booking["guests"].append(guest)
                took_places = where == "going"
                self.ctx.record("signup", by=actor, member=member, trip_id=trip["id"])
                self._tell_guest_change(trip, member, actor, where, booking)
            if where == "waiting" and self.is_late(trip) and need(booking) <= self.free(trip):
                self._take_late_place(trip, member, booking, actor, "signup")
                took_places = True
        if took_places:
            self._note_late_take(trip)
        self._settle(trip, free_before)
        return self._status(trip, member)

    def accept(self, actor, trip_id, body):
        trip = self._open_trip(trip_id)
        guest = self._guest(body)
        where, booking = self._find(trip, actor["id"])
        if where != "waiting":
            raise conflict("You are not on the waiting list for this trip, so there is nothing to accept.")
        extra = 1 if guest and guest.lower() not in (g.lower() for g in booking["guests"]) else 0
        if extra and len(booking["guests"]) >= self.ctx.config.guest_limit:
            raise conflict("You can't bring any more guests on this trip.")
        if not self.is_late(trip):
            raise conflict("Places are still handed out automatically, so there is nothing to accept yet.")
        if need(booking) + extra > self.free(trip):
            raise conflict("Sorry, that place has gone or there isn't room for everyone in your booking. You are still on the waiting list.")
        if extra:
            booking["guests"].append(guest)
        free_before = self.free(trip)
        self._take_late_place(trip, actor, booking, actor, "accepted")
        self._note_late_take(trip)
        self._settle(trip, free_before)
        return self._status(trip, actor)

    def dropout(self, actor, trip_id, body):
        trip = self._open_trip(trip_id)
        member = self._target(actor, body)
        where, booking = self._find(trip, member["id"])
        if booking is None:
            return {"status": "none"}
        free_before = self.free(trip)
        if body.get("guest_only") is True:
            if not booking["guests"]:
                return self._status(trip, member)
            name = body.get("guest_name")
            lowered = [g.lower() for g in booking["guests"]]
            pick = lowered.index(name.lower()) if isinstance(name, str) and name.lower() in lowered else -1
            booking["guests"].pop(pick)
            self.ctx.record("dropout", by=actor, member=member, trip_id=trip["id"])
            self._tell_guest_change(trip, member, actor, where, booking)
        else:
            trip[where].remove(booking)
            self.ctx.record("dropout", by=actor, member=member, trip_id=trip["id"])
            self._tell_member("dropout", trip, member, actor, "dropped you out of")
        self._settle(trip, free_before)
        return self._status(trip, member)

    def _status(self, trip, member):
        where, booking = self._find(trip, member["id"])
        if booking is None:
            return {"status": "none"}
        result = {"status": where}
        if where == "waiting":
            result["position"] = trip["waiting"].index(booking) + 1
        if booking["guests"]:
            result["guest_name"] = booking["guests"][0]
        return result

    def _log_and_confirm(self, action, phrase, kind, trip, member, actor):
        self.ctx.record(action, by=actor, member=member, trip_id=trip["id"])
        self._tell_member(kind, trip, member, actor, phrase)

    def _tell_guest_change(self, trip, member, actor, where, booking):
        guests = ", ".join(booking["guests"]) or "none"
        self._tell_member("guest_changed", trip, member, actor, "changed the guests on your booking for",
                          status="going" if where == "going" else "waiting", guests=guests)

    def _take_late_place(self, trip, member, booking, actor, action):
        trip["waiting"].remove(booking)
        trip["going"].append(booking)
        self.ctx.record(action, by=actor, member=member, trip_id=trip["id"])
        self._tell_member("signup", trip, member, actor, "signed you up for")

    # -- promotion, the late window, reminders ------------------------------

    def _settle(self, trip, free_before):
        """After any change: hand out free places (or announce them in the late window)."""
        late = self.is_late(trip)
        if not late and not trip["cancelled"]:
            for booking in list(trip["waiting"]):
                if need(booking) <= self.free(trip):
                    trip["waiting"].remove(booking)
                    trip["going"].append(booking)
                    member = self.ctx.data["members"][str(booking["member_id"])]
                    self.ctx.record("promoted", member=member, trip_id=trip["id"])
                    self._mail("promoted", trip, member)
        free_after = self.free(trip)
        if free_after == 0:
            trip[LATE_TAKEN_NOTE] = False
        elif late and free_after > free_before:
            trip[LATE_TAKEN_NOTE] = True
            for member in self._contacts(trip) + [
                    self.ctx.data["members"][str(b["member_id"])] for b in trip["waiting"]]:
                self._mail("late_place_free", trip, member)
        self.sweep_reminders_for(trip)

    def _note_late_take(self, trip):
        """Tell the contacts when a place they were told about has been taken."""
        if self.is_late(trip) and trip[LATE_TAKEN_NOTE]:
            for member in self._contacts(trip):
                self._mail("late_place_taken", trip, member)

    def release_member(self, member):
        """A member was removed: free their places on trips that are still to come."""
        for trip in self._trips.values():
            if trip["cancelled"] or self.has_started(trip):
                continue
            where, booking = self._find(trip, member["id"])
            if booking:
                free_before = self.free(trip)
                trip[where].remove(booking)
                self._settle(trip, free_before)

    def drop_contact(self, member_id):
        for trip in self._trips.values():
            if member_id in trip["contacts"]:
                trip["contacts"].remove(member_id)

    def reminder_time(self, trip):
        """Reminder_days before the start, at reminder_hour o'clock club time."""
        zone = self.ctx.config.timezone
        start = self._starts(trip).astimezone(zone)
        day = start.date() - timedelta(days=self.ctx.config.reminder_days)
        local = datetime(day.year, day.month, day.day, self.ctx.config.reminder_hour, tzinfo=zone)
        return local.astimezone(self._starts(trip).tzinfo)

    def sweep_reminders_for(self, trip):
        """Send each going member the reminder for the trip's current time, once."""
        if trip["cancelled"] or self.has_started(trip) or self._now() < self.reminder_time(trip):
            return False
        due = format_time(self.reminder_time(trip))
        sent = False
        for booking in trip["going"]:
            key = str(booking["member_id"])
            if trip["reminded"].get(key) != due:
                trip["reminded"][key] = due
                self._mail("reminder", trip, self.ctx.data["members"][key])
                sent = True
        return sent

    def sweep_reminders(self):
        results = [self.sweep_reminders_for(t) for t in list(self._trips.values())]
        return any(results)
