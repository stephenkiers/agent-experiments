"""Trips, bookings and the waiting list.

A trip has `bookings` in the order people joined. A booking is a member plus
optional guests, and is either "going" (has places) or "waiting". A waiting
booking with `offer_expires_at` set is being held a place (see `reconcile`).

`reconcile(trip)` is the single place that decides who gets a freed place. It
is safe to call at any time and is called after every change and on every tick.
"""
import datetime as dt

from .clock import format_utc, parse_utc, reminder_due
from .errors import ApiError


def size(booking):
    return 1 + len(booking["guests"])


def short_name(full_name):
    """'Mary O'Neil' -> 'Mary O.' (members see only this, never full names)."""
    parts = full_name.split()
    return parts[0] if len(parts) < 2 else f"{parts[0]} {parts[-1][0].upper()}."


def _plural_guests(count):
    return "guest" if count == 1 else f"{count} guests"


class Trips:
    def __init__(self, ctx):
        self.ctx = ctx

    # ---------------------------------------------------------------- basics
    @property
    def _trips(self):
        return self.ctx.store.data["trips"]

    def find(self, trip_id):
        for trip in self._trips:
            if trip["id"] == trip_id:
                return trip
        raise ApiError(404, "We could not find that trip.")

    def _starts(self, trip):
        return parse_utc(trip["starts_at"])

    def started(self, trip):
        return self.ctx.now() >= self._starts(trip)

    def in_late_window(self, trip):
        hours = self.ctx.config.late_window_hours
        return self.ctx.now() >= self._starts(trip) - dt.timedelta(hours=hours)

    @staticmethod
    def booking(trip, member_id):
        for booking in trip["bookings"]:
            if booking["member_id"] == member_id:
                return booking
        return None

    @staticmethod
    def going(trip):
        return [b for b in trip["bookings"] if b["state"] == "going"]

    @staticmethod
    def waiting(trip):
        return [b for b in trip["bookings"] if b["state"] == "waiting"]

    def taken(self, trip):
        return sum(size(b) for b in self.going(trip))

    def free(self, trip):
        """Places not taken (ignoring any held for an offer)."""
        return trip["places"] - self.taken(trip)

    def _check_open(self, trip):
        if trip["cancelled"]:
            raise ApiError(409, "This trip has been cancelled.")
        if self.started(trip):
            raise ApiError(409, "This trip has already started.")

    # ------------------------------------------------------------------ mail
    def contacts(self, trip):
        """Contacts who are still active organisers."""
        found = (self.ctx.member(i) for i in trip["contacts"])
        return [m for m in found if m and m["active"] and m["organiser"]]

    def reply_to(self, trip):
        emails = [m["email"] for m in self.contacts(trip)]
        return emails or [self.ctx.config.club_contact]

    def _mail(self, kind, member_id, trip, template=None):
        member = self.ctx.member(member_id)
        mailer = self.ctx.mailer
        mailer.queue(kind, member["email"], template or kind,
                     mailer.values(member, trip), self.reply_to(trip))

    def _alert_contacts(self, trip, template):
        mailer = self.ctx.mailer
        people = self.contacts(trip) or [{"email": self.ctx.config.club_contact,
                                          "name": "organiser"}]
        for person in people:
            mailer.queue("organiser_alert", person["email"], template,
                         mailer.values(person, trip), self.reply_to(trip))

    # ----------------------------------------------------------------- views
    def _me(self, trip, member):
        booking = self.booking(trip, member["id"])
        me = {"status": "none", "position": None, "guest_name": None,
              "offer_expires_at": None}
        if booking:
            me["guest_name"] = ", ".join(booking["guests"]) or None
            if booking["state"] == "going":
                me["status"] = "going"
            else:
                me["status"] = "offered" if booking["offer_expires_at"] else "waiting"
                me["position"] = self.waiting(trip).index(booking) + 1
                me["offer_expires_at"] = booking["offer_expires_at"]
        return me

    def _person(self, booking):
        member = self.ctx.member(booking["member_id"])
        return {"member_id": member["id"], "name": member["name"], "phone": member["phone"],
                "guest_name": ", ".join(booking["guests"]) or None,
                "guests": list(booking["guests"])}

    def view(self, trip, viewer):
        mine = self.booking(trip, viewer["id"])
        out = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
               "places": trip["places"], "places_taken": self.taken(trip),
               "cancelled": trip["cancelled"], "me": self._me(trip, viewer)}
        if viewer["organiser"]:
            out["contacts"] = [m["id"] for m in self.contacts(trip)]
            out["going"] = [self._person(b) for b in self.going(trip)]
            out["waiting"] = [self._person(b) for b in self.waiting(trip)]
        elif mine and mine["state"] == "going":
            out["going"] = [{"name": self._going_name(b)} for b in self.going(trip)]
        return out

    def _going_name(self, booking):
        name = short_name(self.ctx.member(booking["member_id"])["name"])
        guests = len(booking["guests"])
        return f"{name} + {_plural_guests(guests)}" if guests else name

    def list(self, viewer, include_past):
        now = self.ctx.now()
        trips = [t for t in self._trips if include_past or self._starts(t) > now]
        trips.sort(key=lambda t: (self._starts(t), t["id"]))
        return {"trips": [self.view(t, viewer) for t in trips]}

    def get(self, viewer, trip_id):
        return self.view(self.find(trip_id), viewer)

    # ------------------------------------------------------- organiser edits
    def _check_title(self, body):
        title = body.get("title")
        if not isinstance(title, str) or not title.strip():
            raise ApiError(400, "Please give the trip a title.", "title")
        return title.strip()

    def _check_start(self, body):
        starts = parse_utc(body.get("starts_at"))
        if not starts:
            raise ApiError(400, "Please give the start time as a UTC date and time, "
                                "like 2027-05-01T08:00:00Z.", "starts_at")
        if starts <= self.ctx.now():
            raise ApiError(400, "The start time must be in the future.", "starts_at")
        return format_utc(starts)

    @staticmethod
    def _check_places(body):
        places = body.get("places")
        if not isinstance(places, int) or isinstance(places, bool) or places < 1:
            raise ApiError(400, "Please give a number of places of at least one.", "places")
        return places

    def _check_contacts(self, body):
        ids = body.get("contacts")
        if not isinstance(ids, list):
            raise ApiError(400, "Please give the contacts as a list of organiser ids.",
                           "contacts")
        for member_id in ids:
            member = None if isinstance(member_id, bool) else self.ctx.member(member_id)
            if not member or not member["active"] or not member["organiser"]:
                raise ApiError(400, "Every contact must be an organiser of the club.",
                               "contacts")
        return list(dict.fromkeys(ids))

    def create(self, actor, body):
        title = self._check_title(body)
        starts_at = self._check_start(body)
        places = self._check_places(body)
        contacts = (self._check_contacts(body) if "contacts" in body else [actor["id"]])
        data = self.ctx.store.data
        trip = {"id": data["next_trip_id"], "title": title, "starts_at": starts_at,
                "places": places, "cancelled": False, "contacts": contacts,
                "created_by": actor["id"], "bookings": [], "late_free_sent": 0}
        data["next_trip_id"] += 1
        self._trips.append(trip)
        self.ctx.log("trip_created", actor, None, trip["id"])
        return 201, {"id": trip["id"]}

    def edit(self, actor, trip_id, body):
        trip = self.find(trip_id)
        editable = ("title", "starts_at", "places", "contacts")
        if not any(key in body for key in editable):
            raise ApiError(400, "Please say what to change: title, start time, places "
                                "or contacts.")
        new = {}
        if "title" in body:
            new["title"] = self._check_title(body)
        if "starts_at" in body:
            new["starts_at"] = self._check_start(body)
        if "places" in body:
            new["places"] = self._check_places(body)
        if "contacts" in body:
            new["contacts"] = self._check_contacts(body)
        if (trip["cancelled"] or self.started(trip)) and set(new) - {"contacts"}:
            self._check_open(trip)   # explains why it can no longer be changed
        changed = {k: v for k, v in new.items() if trip[k] != v}
        trip.update(changed)
        recipients = [b["member_id"] for b in trip["bookings"]]
        if "starts_at" in changed:
            for booking in trip["bookings"]:
                booking["reminded"] = False    # the old reminder had the wrong time
            for member_id in recipients:
                self._mail("trip_changed", member_id, trip)
        if "title" in changed:
            for member_id in recipients:
                self._mail("title_changed", member_id, trip)
        if changed:
            self.ctx.log("trip_changed", actor, None, trip["id"])
            self.reconcile(trip, freed="places" in changed)
        return 200, self.view(trip, actor)

    def cancel(self, actor, trip_id):
        trip = self.find(trip_id)
        if trip["cancelled"]:
            return 200, self.view(trip, actor)
        if self.started(trip):
            self._check_open(trip)
        trip["cancelled"] = True
        for booking in trip["bookings"]:
            booking["offer_expires_at"] = None
            self._mail("cancelled", booking["member_id"], trip)
        self.ctx.log("trip_cancelled", actor, None, trip["id"])
        return 200, self.view(trip, actor)

    # ------------------------------------------------------------- reconcile
    def reconcile(self, trip, freed=False):
        """Hand out free places by the rules. Idempotent.

        Outside the late window: the first waiting booking that fits gets the
        place (bookings that do not fit are passed over but keep their turn).
        If only member-plus-guest bookings are waiting and one place is free, it
        is offered to them one at a time, each for claim_hours; they can take it
        without the guest.
        Inside the late window nothing is handed out: everyone waiting is
        emailed about a free place and the first to accept gets it.
        """
        if trip["cancelled"] or self.started(trip):
            return
        waiting = self.waiting(trip)
        if freed:
            for booking in waiting:
                booking["offer_passed"] = False
        if self.in_late_window(trip):
            for booking in waiting:
                booking["offer_expires_at"] = None
            self._announce_late_places(trip)
            return
        trip["late_free_sent"] = 0
        now = self.ctx.now()
        for booking in waiting:
            if booking["offer_expires_at"] and parse_utc(booking["offer_expires_at"]) <= now:
                booking["offer_expires_at"] = None
                booking["offer_passed"] = True
        while True:
            waiting = self.waiting(trip)
            offered = [b for b in waiting if b["offer_expires_at"]]
            for booking in offered:     # room has grown enough for the whole booking
                if size(booking) <= self.free(trip):
                    self._promote(trip, booking)
                    break
            else:
                available = self.free(trip) - len(offered)
                if available <= 0:
                    return
                fits = next((b for b in waiting
                             if not b["offer_expires_at"] and size(b) <= available), None)
                if fits:
                    self._promote(trip, fits)
                    continue
                candidate = next((b for b in waiting if not b["offer_passed"]
                                  and not b["offer_expires_at"]), None)
                if offered or not candidate:
                    return
                hours = self.ctx.config.claim_hours
                candidate["offer_expires_at"] = format_utc(now + dt.timedelta(hours=hours))
                self._mail("offer", candidate["member_id"], trip)

    def _promote(self, trip, booking, log=True):
        booking["state"] = "going"
        booking["offer_expires_at"] = None
        booking["reminded"] = False
        if log:
            self.ctx.log("promoted", None, booking["member_id"], trip["id"])
        self._mail("promoted", booking["member_id"], trip)

    def _announce_late_places(self, trip):
        """Once per newly freed place in the late window, tell everyone waiting."""
        free, waiting = self.free(trip), self.waiting(trip)
        if free <= 0:
            trip["late_free_sent"] = 0
        elif not waiting or free < trip["late_free_sent"]:
            trip["late_free_sent"] = free
        elif free > trip["late_free_sent"]:
            trip["late_free_sent"] = free
            for booking in waiting:
                solo = size(booking) > free
                self._mail("late_free", booking["member_id"], trip,
                           "late_free_solo" if solo else "late_free")
            self._alert_contacts(trip, "alert_free")

    # --------------------------------------------------------------- reminders
    def send_reminders(self):
        cfg, now = self.ctx.config, self.ctx.now()
        for trip in self._trips:
            starts = self._starts(trip)
            if trip["cancelled"] or now >= starts:
                continue
            if now < reminder_due(starts, cfg.tz, cfg.reminder_days, cfg.reminder_hour):
                continue
            for booking in self.going(trip):
                if not booking["reminded"]:
                    booking["reminded"] = True
                    self._mail("reminder", booking["member_id"], trip)

    def housekeeping(self):
        for trip in self._trips:
            self.reconcile(trip)
        self.send_reminders()

    # ------------------------------------------------------- member actions
    def _target(self, actor, body):
        """Who an action is for: the caller, or (organisers only) `member_id`."""
        if "member_id" not in body or body["member_id"] == actor["id"]:
            return actor
        if not actor["organiser"]:
            raise ApiError(403, "Only organisers can do this for another member.")
        target = self.ctx.member(body["member_id"]) if isinstance(
            body["member_id"], int) and not isinstance(body["member_id"], bool) else None
        if not target or not target["active"]:
            raise ApiError(404, "We could not find that member.", "member_id")
        return target

    @staticmethod
    def _guest_name(body):
        if "guest_name" not in body:
            return None
        name = body["guest_name"]
        if not isinstance(name, str) or not name.strip():
            raise ApiError(400, "Please give the guest's name.", "guest_name")
        return name.strip()

    def _state_reply(self, trip, booking):
        reply = ({"status": "going", "waiting": False} if booking["state"] == "going"
                 else {"status": "waiting", "waiting": True,
                       "position": self.waiting(trip).index(booking) + 1})
        if booking["guests"]:
            reply["guest_name"] = ", ".join(booking["guests"])
        return reply

    def _tell_member(self, actor, target, trip, ordinary, by_organiser):
        """Confirm to the member; an organiser acting for them is a different mail."""
        if actor["id"] == target["id"]:
            self._mail(ordinary[0], target["id"], trip, ordinary[1])
        else:
            self._mail("by_organiser", target["id"], trip, by_organiser)

    def signup(self, actor, trip_id, body):
        trip = self.find(trip_id)
        target = self._target(actor, body)
        guest = self._guest_name(body)
        self._check_open(trip)
        self.reconcile(trip)
        limit = self.ctx.config.guest_limit
        booking = self.booking(trip, target["id"])
        if guest and limit == 0:
            raise ApiError(409, "Guests are not allowed on trips.", "guest_name")
        if booking:
            if guest and guest.lower() not in (g.lower() for g in booking["guests"]):
                self._add_guest(actor, target, trip, booking, guest, limit)
            return 200, self._state_reply(trip, booking)
        wanted = 2 if guest else 1
        late = self.in_late_window(trip)
        if late and self.waiting(trip) and self.free(trip) > 0:
            raise ApiError(409, "A free place is being kept for people already on the "
                                "waiting list. Please join the list instead.")
        available = self.free(trip) - self._held(trip)
        booking = {"member_id": target["id"], "guests": [guest] if guest else [],
                   "state": "going" if available >= wanted else "waiting",
                   "offer_expires_at": None, "offer_passed": False, "reminded": False}
        trip["bookings"].append(booking)
        self.ctx.log("signup", actor, target["id"], trip["id"])
        if booking["state"] == "going":
            self._tell_member(actor, target, trip, ("signup", "signup"), "by_organiser_signup")
        else:
            self._tell_member(actor, target, trip, ("waiting", "waiting"),
                              "by_organiser_waiting")
            self.reconcile(trip)    # a lone member-plus-guest may be offered the free place
        return 200, self._state_reply(trip, booking)

    def _held(self, trip):
        return sum(1 for b in self.waiting(trip) if b["offer_expires_at"])

    def _add_guest(self, actor, target, trip, booking, guest, limit):
        if len(booking["guests"]) >= limit:
            raise ApiError(409, "You can bring only one guest on a trip." if limit == 1
                           else f"You can bring at most {limit} guests on a trip.",
                           "guest_name")
        if booking["state"] != "going":
            raise ApiError(409, "You can add a guest once you have a place on the trip.",
                           "guest_name")
        if self.free(trip) - self._held(trip) < 1:
            raise ApiError(409, "There is no room left for a guest. Your booking has not "
                                "changed.", "guest_name")
        booking["guests"].append(guest)
        self.ctx.log("guest_added", actor, target["id"], trip["id"])
        self._tell_member(actor, target, trip, ("signup", "guest_added"), "by_organiser_guest")

    def dropout(self, actor, trip_id, body):
        trip = self.find(trip_id)
        target = self._target(actor, body)
        guest = self._guest_name(body)
        self._check_open(trip)
        self.reconcile(trip)
        booking = self.booking(trip, target["id"])
        if guest:
            if booking:
                self._remove_guest(actor, target, trip, booking, guest)
                return 200, self._state_reply(trip, booking)
            return 200, {"status": "out"}
        if booking:
            was_going = booking["state"] == "going"
            trip["bookings"].remove(booking)
            self.ctx.log("dropout", actor, target["id"], trip["id"])
            self._tell_member(actor, target, trip, ("dropout", "dropout"),
                              "by_organiser_dropout")
            if was_going:
                if self.in_late_window(trip):
                    self._alert_contacts(trip, "alert_dropout")
                self.reconcile(trip, freed=True)
        return 200, {"status": "out"}

    def _remove_guest(self, actor, target, trip, booking, guest):
        names = [g for g in booking["guests"] if g.lower() == guest.lower()]
        if not names:
            return   # already gone: a repeat click is not an error
        booking["guests"].remove(names[0])
        self.ctx.log("guest_removed", actor, target["id"], trip["id"])
        self._tell_member(actor, target, trip, ("dropout", "guest_removed"),
                          "by_organiser_guest")
        self.reconcile(trip, freed=True)

    def accept(self, actor, trip_id, body):
        """Take a place that is free: one held for you, or in the late window."""
        trip = self.find(trip_id)
        self._check_open(trip)
        with_guest = body.get("with_guest", False)
        if not isinstance(with_guest, bool):
            raise ApiError(400, "Please say yes or no to bringing your guest.", "with_guest")
        self.reconcile(trip)
        booking = self.booking(trip, actor["id"])
        if booking and booking["state"] == "going":
            return 200, {"status": "going", "waiting": False}
        late = self.in_late_window(trip)
        if not booking or (not late and not booking["offer_expires_at"]):
            raise ApiError(409, "There is no place available for you to accept on this trip.")
        need = size(booking) if with_guest else 1
        if self.free(trip) < need:
            raise ApiError(409, "There is no place left to accept"
                           if need == 1 else
                           "There are not two places free. You can accept a place without "
                           "your guest instead.")
        if not with_guest and booking["guests"]:
            booking["guests"] = []
            self.ctx.log("guest_removed", actor, actor["id"], trip["id"])
        self.ctx.log("accepted", actor, actor["id"], trip["id"])
        self._promote(trip, booking, log=False)
        if late:
            for other in self.waiting(trip):
                self._mail("late_taken", other["member_id"], trip)
            self._alert_contacts(trip, "alert_promoted")
        self.reconcile(trip)
        return 200, {"status": "going", "waiting": False}

    # ---------------------------------------------------- member leaves club
    def release_member(self, actor, member):
        """A member was switched off: free their places on trips still to come."""
        for trip in self._trips:
            booking = self.booking(trip, member["id"])
            if not booking or trip["cancelled"] or self.started(trip):
                continue
            was_going = booking["state"] == "going"
            trip["bookings"].remove(booking)
            self.ctx.log("dropout", actor, member["id"], trip["id"])
            if was_going and self.in_late_window(trip):
                self._alert_contacts(trip, "alert_dropout")
            self.reconcile(trip, freed=True)
