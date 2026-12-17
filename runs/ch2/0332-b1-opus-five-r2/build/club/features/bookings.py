"""Bookings: signing up, dropping out, accepting offered places and guests.

Anyone logged in, for themselves; an organiser may act for any current
member by adding ``"member_id"`` to the body (client answer Q4):

* ``POST /trips/{id}/signup`` ``{}`` or ``{"guest_name": "Sam"}``.
  A place if one is free (and, in the late window, nobody waiting could use
  it), otherwise the end of the waiting list. A member and their guest always
  go or wait together (Q43). Signing up again just shows where you stand;
  signing up again with a ``guest_name`` adds a guest to the booking, keeping
  the place or queue spot (plan item 17). Adding a guest to a place needs a
  free place, else 409 ``trip_full`` and nothing changes. A guest when
  ``guest_limit`` is 0 is 409 ``guest_limit``. Sending a different guest name
  when there already is a guest renames the guest.
* ``POST /trips/{id}/dropout`` ``{}``. Gives up the place or queue spot.
  Dropping out of a trip you are not on answers 200 ``{"status": "none"}``
  (plan item 37, as the client changed it).
* ``POST /trips/{id}/accept`` ``{}``. In the late window, takes a place that is
  on offer (``me.status`` is ``offered``). Anyone too late gets 409
  ``place_gone`` and stays on the waiting list (plan item 6). Accepting when
  you already have a place just says so.
* ``DELETE /trips/{id}/guest``. Removes the guest; the member keeps their
  place or queue spot (plan item 16). With no guest it just shows the status.

Each replies ``{"status": "going"}``, ``{"status": "waiting", "position": n}``
or ``{"status": "none"}`` for the member concerned. All are refused once the
trip has started (409 ``trip_started``, Q34) or if it was cancelled (409
``trip_cancelled``).

Freed places are passed on by ``settle`` (rules in club/bookings.py): moved up
in order outside the late window, offered to everyone waiting inside it. This
also runs when places are raised, the start time moves, or a member with
places is switched off (Q18).

Mail (plan item 8), all with ``reply_to`` set to the trip's contacts, goes to
the member concerned even when an organiser acted for them:
``signup`` (a place), ``waiting`` (on the list, with position), ``promoted``
(moved up automatically), ``offer`` (late window: a place you may accept),
``dropout`` and ``guest`` (guest added, renamed or removed). An offer still
unsent when the trip starts is never sent (plan item 34). In the late
window the trip's contacts also get ``contact_notice`` when someone gains or
gives up a place, so they can phone people (plan item 9).

Every sign-up, drop-out, acceptance and guest change is written to the
organiser log, with who did it and for whom (plan item 7).
"""

from .. import actionlog, bookings, events, members, trips
from ..errors import conflict, not_allowed, not_found
from ..validate import field_int, field_str
from .trips import find_trip, refuse_unless_open

GUEST_NAME_MAX = 100


def read_guest_name(body):
    return field_str(body, "guest_name", required=False, max_length=GUEST_NAME_MAX)


def member_acted_for(state, caller, body):
    """The member the call is about: the caller, or ``member_id`` for organisers."""
    member_id = field_int(body, "member_id", required=False)
    if member_id is None or member_id == caller["id"]:
        return caller
    if not caller["organiser"]:
        raise not_allowed("Only an organiser can do that for someone else.")
    member = members.get_member(state, member_id)
    if member is None or not member["active"]:
        raise not_found("There is no current member with that id.")
    return member


def status_words(trip, member_id):
    """The member's booking in words, for mail: "going", "waiting (position 2)"."""
    status = trips.booking_status(trip, member_id)
    if status["status"] == "waiting":
        return f"on the waiting list (position {status['position']})"
    if status["status"] == "going":
        return "going"
    return "not booked"


def setup(app):
    router = app.router
    guest_limit = app.settings.guest_limit

    # -- mail ------------------------------------------------------------

    def mail_member(state, trip, member_id, kind, now, **values):
        """Email the member concerned about their own booking."""
        member = members.get_member(state, member_id)
        if member is None or not member["active"] or not member["email"]:
            return  # switched off members get no mail (Q18)
        shown = {
            "name": member["name"],
            "title": trip["title"],
            "starts_at": trips.starts_at(trip),
            "dropout_instructions": trips.DROPOUT_INSTRUCTIONS,
            "status": status_words(trip, member_id),
        }
        shown.update(values)
        app.mailer.queue(
            state, kind, to=member["email"], now=now, values=shown,
            reply_to=trips.reply_to(state, trip, app.club_contact(state)),
            # An offer not sent by the start is no use (plan item 34).
            trip_id=trip["id"], expires_at=trips.starts_at(trip) if kind == "offer" else None,
        )

    def notify_contacts(state, trip, member_id, what, now):
        """In the late window, tell the trip's contacts who gained or lost a place (plan item 9)."""
        if not trips.in_late_window(trip, now, app.late_window):
            return
        member = members.get_member(state, member_id)
        for address in trips.reply_to(state, trip, app.club_contact(state)):
            contact = members.find_by_email(state, address)
            app.mailer.queue(
                state, "contact_notice", to=address, now=now,
                values={
                    "name": contact["name"] if contact else "organiser",
                    "member_name": members.display_name(member),
                    "status": what,
                    "title": trip["title"],
                    "starts_at": trips.starts_at(trip),
                },
            )

    # -- passing places on -----------------------------------------------

    def gained_place(state, trip, member_id, now):
        app.events.emit(events.PLACE_GAINED, state, trip, member_id, now)

    def settle(state, trip, now):
        """Pass free places on by the agreed rules (see club/bookings.py).

        Outside the late window, waiting people move up in order and are
        emailed. Inside it, everyone waiting who fits the free places is
        emailed an offer once; ``offer_sent`` on their booking remembers that
        until the places stop fitting them, so a later freed place offers
        again.
        """
        if trip["cancelled"] or trips.has_started(trip, now):
            return
        if trips.in_late_window(trip, now, app.late_window):
            for booking in trip["waiting"]:
                if trips.is_offered(trip, booking, now, app.late_window):
                    if not booking.get("offer_sent"):
                        booking["offer_sent"] = True
                        mail_member(state, trip, booking["member_id"], "offer", now)
                else:
                    booking.pop("offer_sent", None)
            return
        for booking in bookings.promote_in_order(trip):
            mail_member(state, trip, booking["member_id"], "promoted", now)
            gained_place(state, trip, booking["member_id"], now)

    # -- endpoint helpers ------------------------------------------------

    def open_call(ctx, state, trip_id, doing):
        """(caller, member concerned, trip) after the shared checks."""
        caller = ctx.member(state)
        member = member_acted_for(state, caller, ctx.body)
        trip = find_trip(state, trip_id)
        refuse_unless_open(trip, ctx.now(), doing)
        return caller, member, trip

    def refuse_guest_if_not_allowed():
        if guest_limit < 1:
            raise conflict("guest_limit", "The club does not allow guests on trips.")

    def join(state, trip, caller, member, guest_name, now):
        if guest_name is not None:
            refuse_guest_if_not_allowed()
        booking = {"member_id": member["id"], "guest_name": guest_name}
        actionlog.record(state, now, actionlog.SIGNUP, by=caller, member=member, trip_id=trip["id"])
        if bookings.can_take_now(trip, trips.people(booking)):
            trip["going"].append(booking)
            mail_member(state, trip, member["id"], "signup", now, guest_name=guest_name)
            notify_contacts(state, trip, member["id"], "going", now)
            gained_place(state, trip, member["id"], now)
        else:
            trip["waiting"].append(booking)
            position = len(trip["waiting"])
            mail_member(state, trip, member["id"], "waiting", now, position=position, guest_name=guest_name)
            settle(state, trip, now)  # in the late window they may be offered a place at once

    def add_guest(state, trip, caller, member, status, booking, guest_name, now):
        refuse_guest_if_not_allowed()
        had_guest = bool(booking.get("guest_name"))
        if status == "going" and not had_guest:
            if not bookings.can_take_now(trip, 1):
                raise conflict(
                    "trip_full",
                    "There is no free place for a guest on this trip, so your booking is unchanged.",
                )
            notify_contacts(state, trip, member["id"], f"going with a guest ({guest_name})", now)
        booking["guest_name"] = guest_name
        actionlog.record(state, now, actionlog.GUEST_ADDED, by=caller, member=member, trip_id=trip["id"])
        settle(state, trip, now)  # a waiting member now needs two places
        mail_member(state, trip, member["id"], "guest", now, guest_name=guest_name)

    # -- endpoints -------------------------------------------------------

    @router.route("POST", "/trips/{id}/signup")
    def sign_up(ctx, id):
        now = ctx.now()
        guest_name = read_guest_name(ctx.body)
        with app.store.transaction() as state:
            caller, member, trip = open_call(ctx, state, id, "sign up for")
            status, _, booking = trips.find_booking(trip, member["id"])
            if booking is None:
                join(state, trip, caller, member, guest_name, now)
            elif guest_name is not None and guest_name != booking.get("guest_name"):
                add_guest(state, trip, caller, member, status, booking, guest_name, now)
            return trips.booking_status(trip, member["id"])

    @router.route("POST", "/trips/{id}/dropout")
    def drop_out(ctx, id):
        now = ctx.now()
        with app.store.transaction() as state:
            caller, member, trip = open_call(ctx, state, id, "drop out of")
            status, index, booking = trips.find_booking(trip, member["id"])
            if booking is not None:
                del trip[status][index]
                actionlog.record(state, now, actionlog.DROPOUT, by=caller, member=member, trip_id=trip["id"])
                mail_member(state, trip, member["id"], "dropout", now)
                if status == "going":
                    notify_contacts(state, trip, member["id"], "dropped out", now)
                    app.events.emit(events.PLACE_LOST, state, trip, member["id"], now)
                settle(state, trip, now)
            return trips.booking_status(trip, member["id"])

    @router.route("POST", "/trips/{id}/accept")
    def accept(ctx, id):
        now = ctx.now()
        with app.store.transaction() as state:
            caller, member, trip = open_call(ctx, state, id, "accept a place on")
            status, _, booking = trips.find_booking(trip, member["id"])
            if status == "going":
                return trips.booking_status(trip, member["id"])
            if booking is None:
                raise conflict(
                    "place_gone",
                    "You are not on the waiting list for this trip, so there is no place to accept. "
                    "Sign up instead.",
                )
            if trips.people(booking) > trips.free_places(trip):
                raise conflict(
                    "place_gone",
                    "Sorry, someone else accepted the place first. You are still on the waiting list.",
                )
            bookings.move_to_going(trip, booking)
            actionlog.record(state, now, actionlog.ACCEPT, by=caller, member=member, trip_id=trip["id"])
            mail_member(state, trip, member["id"], "signup", now, guest_name=booking.get("guest_name"))
            notify_contacts(state, trip, member["id"], "going (accepted a freed place)", now)
            gained_place(state, trip, member["id"], now)
            settle(state, trip, now)
            return trips.booking_status(trip, member["id"])

    @router.route("DELETE", "/trips/{id}/guest")
    def remove_guest(ctx, id):
        now = ctx.now()
        with app.store.transaction() as state:
            caller, member, trip = open_call(ctx, state, id, "change the guest on")
            status, _, booking = trips.find_booking(trip, member["id"])
            if booking is not None and booking.get("guest_name"):
                booking["guest_name"] = None
                booking.pop("offer_sent", None)
                actionlog.record(state, now, actionlog.GUEST_REMOVED, by=caller, member=member, trip_id=trip["id"])
                if status == "going":
                    notify_contacts(state, trip, member["id"], "going without their guest", now)
                settle(state, trip, now)
                mail_member(state, trip, member["id"], "guest", now, guest_name="none")
            return trips.booking_status(trip, member["id"])

    # -- reacting to other features --------------------------------------

    def free_switched_off_places(state, member, now):
        """A switched-off member loses their future bookings, passed on as usual (Q18)."""
        for trip in trips.all_trips(state):
            if trip["cancelled"] or trips.has_started(trip, now):
                continue  # past trips keep their history (Q19)
            status, index, _ = trips.find_booking(trip, member["id"])
            if status is None:
                continue
            del trip[status][index]
            if status == "going":
                notify_contacts(state, trip, member["id"], "no longer going (switched off)", now)
                app.events.emit(events.PLACE_LOST, state, trip, member["id"], now)
            settle(state, trip, now)

    app.events.on(events.MEMBER_SWITCHED_OFF, free_switched_off_places)
    app.events.on(events.TRIP_PLACES_CHANGED, settle)
    app.events.on(events.TRIP_TIME_CHANGED, settle)  # moving a trip later can leave the late window
