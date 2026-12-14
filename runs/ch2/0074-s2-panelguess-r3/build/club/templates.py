"""Email wording. The secretary edits templates/*.txt; this is the fallback."""

import logging
import os
import string

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

_SIGN_OFF = "\n\nThe walking club\n"


def _text(subject, body):
    return f"Subject: {subject}\n\nHello {{name}},\n\n{body}{_SIGN_OFF}"


# kind -> (built-in wording, placeholders that must stay in it)
BUILT_IN = {
    "login": (_text(
        "Your login link",
        "Use this link to log in:\n\n{link}\n\nIt works for {days} days."), ["link"]),
    "signed_up": (_text(
        "You have a place: {trip}",
        "You have a place on {trip}, {when}{by}.{guest}"), []),
    "waiting": (_text(
        "You are on the waiting list: {trip}",
        "You are number {position} on the waiting list for {trip}, {when}{by}.{guest}"), []),
    "guest_changed": (_text(
        "Your guest: {trip}",
        "Your booking for {trip}, {when}, was changed{by}.{guest}"), ["guest"]),
    "dropped_out": (_text(
        "You have dropped out: {trip}",
        "You are no longer signed up for {trip}, {when}{by}."), []),
    "promoted": (_text(
        "A place for you: {trip}",
        "You now have a place on {trip}, {when}.{guest}\n\n"
        "If you cannot come, please drop out through the club's sign-up service, "
        "or reply to this email."), []),
    "offer": (_text(
        "One place is free: {trip}",
        "One place is free on {trip}, {when}. There is not room for your guest, but "
        "you can take the place yourself. It is held for you until {deadline}.\n\n"
        "To take it, accept it through the club's sign-up service, or reply to this "
        "email. Your guest would no longer be booked. If you do nothing, you keep "
        "your spot on the waiting list."), ["deadline"]),
    "offer_ended": (_text(
        "The single place is no longer held: {trip}",
        "The single place on {trip}, {when}, is no longer held for you. You are still "
        "on the waiting list."), []),
    "place_free": (_text(
        "A place is free: {trip}",
        "A place is free on {trip}, {when}. The first person on the waiting list to "
        "accept it gets it.\n\nAccept it through the club's sign-up service, or reply "
        "to this email."), []),
    "place_free_guest": (_text(
        "A place is free: {trip}",
        "One place is free on {trip}, {when}. It takes two places to bring your guest. "
        "To take this one yourself, remove your guest and then accept it through the "
        "club's sign-up service. The first to accept gets it."), []),
    "reminder": (_text(
        "Reminder: {trip}",
        "This is a reminder that you have a place on {trip}, {when}.{guest}\n\n"
        "If you cannot come, please drop out through the club's sign-up service, or "
        "reply to this email if you cannot, so someone else can have your place."), []),
    "time_changed": (_text(
        "New time: {trip}",
        "The time of {trip} has changed.\n\nWas: {old_when}\nNow: {when}\n\n"
        "You keep your place or your spot on the waiting list."), ["when"]),
    "cancelled": (_text(
        "Cancelled: {trip}", "{trip}, {when}, has been cancelled."), []),
    "contact_dropout": (_text(
        "Late drop-out: {trip}",
        "{member} (phone: {phone}) has dropped out of {trip}, {when}."), ["member", "phone"]),
    "contact_place_taken": (_text(
        "Late place taken: {trip}",
        "{member} (phone: {phone}) now has a place on {trip}, {when}."), ["member", "phone"]),
}


def _fill(template, values, required):
    """Split into subject and body, replacing {placeholders}. Raises ValueError."""
    first, _, body = template.replace("\r\n", "\n").partition("\n")
    if not first.lower().startswith("subject:"):
        raise ValueError("the first line must start with 'Subject:'")
    used = set()

    def fill(text):
        out = []
        for literal, field, spec, conversion in string.Formatter().parse(text):
            out.append(literal)
            if field is None:
                continue
            if field not in values or spec or conversion:
                raise ValueError(f"unknown placeholder {{{field}}}")
            used.add(field)
            out.append(str(values[field]))
        return "".join(out)

    subject, body = fill(first[len("subject:"):].strip()), fill(body.lstrip("\n"))
    missing = set(required) - used
    if missing or not subject or not body.strip():
        raise ValueError(f"missing wording or placeholder(s): {', '.join(sorted(missing))}")
    return subject, body


def render(kind, values):
    """Return (subject, body), falling back to the built-in wording."""
    built_in, required = BUILT_IN[kind]
    path = os.path.join(FOLDER, f"{kind}.txt")
    try:
        with open(path, encoding="utf-8-sig") as f:
            return _fill(f.read(), values, required)
    except (OSError, ValueError) as error:
        logging.error("template %s not usable, using built-in wording: %s", path, error)
        return _fill(built_in, values, required)
