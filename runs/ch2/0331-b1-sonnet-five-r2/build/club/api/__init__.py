"""The endpoints, one module per subject. Each has register(app); list it in MODULES."""
from . import bookings, export, health, log, login, mail, members, reminders, trips

MODULES = (health, login, members, trips, bookings, reminders, log, mail, export)  # hooks run in this order
