"""Feature modules. Each has ``setup(app)``; they are set up in this order."""

from . import bookings, export, login, membership, organiser_log, reminders, system, trips

FEATURES = [system, login, membership, organiser_log, trips, bookings, reminders, export]
