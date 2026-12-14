"""Brings a trip up to date after any change, or when the clock reaches a set time."""

import sqlite3
from dataclasses import replace
from datetime import datetime

from walking import messages, rules
from walking.config import Config
from walking.domain import BookingStatus, Member, Trip
from walking.store import Tx


def stored_member(tx: Tx, member_id: int) -> Member:
    """A member some record refers to. Raises sqlite3.DatabaseError if missing."""
    member = tx.member(member_id)
    if member is None:
        raise sqlite3.DatabaseError(f"member {member_id} is referred to but not stored")
    return member


def stored_trip(tx: Tx, trip_id: int) -> Trip:
    """A trip known to exist. Raises sqlite3.DatabaseError if missing."""
    trip = tx.trip(trip_id)
    if trip is None:
        raise sqlite3.DatabaseError(f"trip {trip_id} is referred to but not stored")
    return trip


def settle(tx: Tx, trip_id: int, now: datetime, config: Config) -> None:
    """Move up or offer places to the waiting, then send due reminders and alerts.

    Safe to repeat: what has been done is recorded in the same transaction.
    Precondition: the trip exists. Raises sqlite3.Error if the database fails.
    """
    trip = stored_trip(tx, trip_id)
    moves = rules.waiting_list_moves(trip, tx.bookings(trip_id), now, config)
    for booking in moves.promote:
        going = replace(booking, status=BookingStatus.GOING, offered=False)
        tx.save_booking(going)
        member = stored_member(tx, booking.member_id)
        tx.queue_mail(messages.booked(member, trip, going, config))
    for booking in moves.offer:
        tx.save_booking(replace(booking, offered=True))
        member = stored_member(tx, booking.member_id)
        tx.queue_mail(messages.offer(member, trip, booking, config))
    for booking in moves.withdraw:
        tx.save_booking(replace(booking, offered=False))

    bookings = tx.bookings(trip_id)
    for booking in bookings:
        if rules.reminder_due(trip, booking, now, config):
            tx.save_booking(replace(booking, reminded=True))
            member = stored_member(tx, booking.member_id)
            tx.queue_mail(messages.reminder(member, trip, booking, config))
    if rules.empty_place_alert_due(trip, bookings, now, config):
        tx.save_trip(replace(trip, alerted=True))
        recipients = [m.email for m in tx.contacts(trip_id)] or [config.club_contact]
        taken = rules.places_taken(bookings)
        for recipient in recipients:
            tx.queue_mail(messages.empty_place(recipient, trip, taken, config))
