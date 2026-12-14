"""Deciding who is told what, and keeping unsent mail true.

Mail is only queued here, in the same transaction as the change it reports.
mail.py sends it afterwards, so a mail outage never loses a sign-up.
"""
from __future__ import annotations

import datetime as dt
import secrets
from collections.abc import Sequence

from . import clock
from .context import Context
from .inputs import email_key
from .limits import MAIL_ID_BYTES
from .models import BOOKING_MAIL, MailKind, Member, Trip


def guest_line(guests: Sequence[str]) -> str:
    return f"Your guest: {', '.join(guests)}\n" if guests else ""


def trip_values(ctx: Context, trip: Trip) -> dict[str, str]:
    return {"title": trip.title, "details": trip.details,
            "when": clock.local_long(trip.starts_at, ctx.config.zone)}


def queue(ctx: Context, kind: MailKind, member: Member, trip: Trip | None = None,
          expires_at: dt.datetime | None = None, **values: str) -> None:
    """Queue an email to a member. Mail about a trip is not sent once it starts."""
    _queue(ctx, kind, member.id, member.email, member.name, trip, expires_at, values)


def _queue(ctx: Context, kind: MailKind, member_id: int | None, recipient: str, name: str,
           trip: Trip | None, expires_at: dt.datetime | None,
           values: dict[str, str]) -> None:
    filled = {"name": name, "site_url": ctx.config.site_url}
    if trip is not None:
        filled.update(trip_values(ctx, trip))
        expires_at = expires_at or trip.starts_at
    filled.update(values)
    ctx.store.add_mail(secrets.token_hex(MAIL_ID_BYTES), kind, member_id, recipient,
                       trip.id if trip else None, filled, ctx.now, expires_at)


def contacts_for(ctx: Context, trip: Trip | None) -> list[tuple[Member | None, str]]:
    """Who answers for a trip: its contacts; failing those the club_contact
    setting; failing that every current organiser. Never a removed member."""
    if trip is not None:
        found = ctx.store.contacts(trip.id)
        if found:
            return [(member, member.email) for member in found]
    address = ctx.config.club_contact
    if address:
        holder = ctx.store.member_by_key(email_key(address))
        if holder is None or holder.active:
            return [(holder, address)]
    return [(member, member.email) for member in ctx.store.organisers()]


def reply_to(ctx: Context, trip: Trip | None) -> list[str]:
    """The addresses replies to a mail should go to."""
    return [address for _, address in contacts_for(ctx, trip)]


def late_place(ctx: Context, trip: Trip, free: int, waiting_names: Sequence[str]) -> None:
    """Some members rely on the phone, so tell organisers about late places."""
    for member, address in contacts_for(ctx, trip):
        _queue(ctx, MailKind.LATE_PLACE, member.id if member else None, address,
               member.name if member else "organiser", trip, None,
               {"free": str(free), "waiting_names": ", ".join(waiting_names) or "nobody"})


def alert_organisers(ctx: Context, problem: str) -> None:
    """Tell every organiser that something needs attention."""
    for member in ctx.store.organisers():
        queue(ctx, MailKind.ALERT, member, problem=problem)


def withdraw_booking_mail(ctx: Context, trip_id: int, member_id: int,
                          gone: bool = False) -> None:
    """Drop unsent mail a booking change has made untrue. `gone` means the
    member is no longer signed up, so trip changes do not concern them."""
    unsent = ctx.store.unsent_member_mail(member_id)
    if any(m.kind == MailKind.REMINDER and m.trip_id == trip_id for m in unsent):
        ctx.store.forget_reminders(trip_id, member_id)  # so it can be queued again
    kinds = (*BOOKING_MAIL, MailKind.TRIP_CHANGED) if gone else BOOKING_MAIL
    ctx.store.delete_trip_mail(trip_id, kinds, member_id)


def refresh_trip_mail(ctx: Context, trip: Trip) -> None:
    """Make unsent mail about a trip show its current name, time and details."""
    for mail in ctx.store.unsent_trip_mail(trip.id):
        ctx.store.rewrite_mail(mail.id, {**mail.values, **trip_values(ctx, trip)},
                               trip.starts_at)
