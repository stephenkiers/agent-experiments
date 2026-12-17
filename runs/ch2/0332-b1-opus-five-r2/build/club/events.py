"""In-process hooks, so one feature can react to another's changes.

A feature that needs to act when something happens elsewhere registers a
function in its ``setup(app)``::

    app.events.on(events.MEMBER_SWITCHED_OFF, free_places)

    def free_places(state, member, now):
        ...  # runs inside the same transaction as the switch-off

The code making the change calls ``app.events.emit(name, state, ...)`` inside
its transaction, so whatever the listeners change (places freed, mail queued)
is saved together with the change itself, or not at all.
"""

# A member was switched off (``DELETE /members/{id}`` or erasure).
# Listeners get ``(state, member, now)``; ``member`` is the working record,
# already marked inactive. Trips use this to free the member's places on
# future trips (passing them on by the normal rules, client answer Q18) and to
# take a switched-off organiser off every trip's contacts (plan item 27).
MEMBER_SWITCHED_OFF = "member_switched_off"

# An organiser stopped being one (``PATCH /members/{id}`` with
# ``"organiser": false``). Listeners get ``(state, member, now)``. Trip
# contacts must be organisers, so trips use this to drop them from contacts.
ORGANISER_DEMOTED = "organiser_demoted"

# A trip's start time moved (``PATCH /trips/{id}`` with a new ``starts_at``).
# Listeners get ``(state, trip, now)``; ``trip["starts_at"]`` is already the
# new time and the people going and waiting have been emailed it. Reminders
# use this to send a fresh one for the new time (plan item 11).
TRIP_TIME_CHANGED = "trip_time_changed"

# A trip's number of places changed. Listeners get ``(state, trip, now)``.
# More places means waiting people move up, or are offered the places in the
# late window (plan item 15). Fewer places never removes anyone (Q5).
TRIP_PLACES_CHANGED = "trip_places_changed"

# A trip was cancelled. Listeners get ``(state, trip, now)``; everyone going
# and waiting has been emailed. Timed work for the trip (reminders, offers)
# should be dropped.
TRIP_CANCELLED = "trip_cancelled"

# A member got a place on a trip: signed up into a free place, was moved up
# from the waiting list, or accepted an offered place. Listeners get
# ``(state, trip, member_id, now)``. Reminders use this to send one straight
# away if the reminder time has already passed (client answer Q13).
PLACE_GAINED = "place_gained"

# A member with a place no longer has it (dropped out, or was switched off).
# Listeners get ``(state, trip, member_id, now)``.
PLACE_LOST = "place_lost"

KNOWN = (
    MEMBER_SWITCHED_OFF, ORGANISER_DEMOTED, TRIP_TIME_CHANGED, TRIP_PLACES_CHANGED, TRIP_CANCELLED,
    PLACE_GAINED, PLACE_LOST,
)


class Events:
    def __init__(self):
        self._listeners = {name: [] for name in KNOWN}

    def on(self, name, fn):
        if name not in self._listeners:
            raise ValueError(f"unknown event {name!r}")
        self._listeners[name].append(fn)

    def emit(self, name, state, *args, **kwargs):
        for fn in self._listeners[name]:
            fn(state, *args, **kwargs)
