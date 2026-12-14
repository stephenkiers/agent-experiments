"""The words of every email.

Each kind of mail has a file in templates/ that the secretary may edit. The
first line is "Subject: ...", then a blank line, then the body. Words in
{braces} are filled in. If a file is broken the standard wording below is used
and the problem is reported, so mail never stops because of a typing slip.
"""
import logging
import os
import string

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates")

# Filled in on every mail about a trip.
TRIP_FIELDS = {"name", "club", "site", "trip", "when", "who", "party"}
SIGN_OFF = "\n\nReply to this email to reach the trip organisers.\n{club}\n"


def _trip(subject, body):
    return f"Subject: {subject}\n\nHello {{name}},\n\n{body}{SIGN_OFF}"


# kind: (standard wording, fields it may use, fields it must use)
STANDARD = {
    "login": (
        "Subject: Your {club} login link\n\nHello {name},\n\nUse this link to log in:\n\n"
        "{link}\n\nIt works for {days} days. If you did not ask for it, you can ignore "
        "this email.\n\n{club}\n",
        {"name", "club", "site", "link", "days"}, {"link"}),
    "signed_up": (_trip(
        "You have a place: {trip}",
        "There is a place for {party} on {trip}, {when}.\nThis change was made by {who}."),
        TRIP_FIELDS, set()),
    "waiting": (_trip(
        "You are on the waiting list: {trip}",
        "The waiting list for {trip}, {when}, now includes {party}. Your position is "
        "number {position}.\nThis change was made by {who}."),
        TRIP_FIELDS | {"position"}, set()),
    "guest_added": (_trip(
        "Guest added: {trip}",
        "Your booking for {trip}, {when}, is now for {party}.\nThis change was made by {who}."),
        TRIP_FIELDS, set()),
    "guest_removed": (_trip(
        "Guest removed: {trip}",
        "Your booking for {trip}, {when}, is now for {party}.\nThis change was made by {who}."),
        TRIP_FIELDS, set()),
    "dropped_out": (_trip(
        "You are no longer booked: {trip}",
        "You are no longer signed up or waiting for {trip}, {when}.\nThis change was made by {who}."),
        TRIP_FIELDS, set()),
    "promoted": (_trip(
        "A place has come up: {trip}",
        "Good news: {party} now have a place on {trip}, {when}. You were next on the "
        "waiting list, and there is nothing you need to do.\n\nIf you cannot come, "
        "please log in at {site} and drop out."),
        TRIP_FIELDS, set()),
    "place_free": (_trip(
        "A place is free, first to accept gets it: {trip}",
        "{free} place(s) have come free on {trip}, {when}. It is close to the trip, so "
        "the first person on the waiting list to accept gets it.\n\nTo accept, log in "
        "at {site} and choose Accept.\n{guest_note}"),
        TRIP_FIELDS | {"free", "guest_note"}, set()),
    "accepted": (_trip(
        "The place is yours: {trip}",
        "{party} now have a place on {trip}, {when}.\nThis change was made by {who}."),
        TRIP_FIELDS, set()),
    "time_changed": (_trip(
        "New time: {trip}",
        "{trip} has moved.\n\nOld time: {old_when}\nNew time: {when}\n\nYou keep your "
        "place or your turn on the waiting list. If you can no longer come, log in at "
        "{site} and drop out."),
        TRIP_FIELDS | {"old_when"}, set()),
    "cancelled": (_trip(
        "Cancelled: {trip}",
        "{trip}, {when}, has been cancelled.\n{reason}"),
        TRIP_FIELDS | {"reason"}, set()),
    "reminder": (_trip(
        "Reminder: {trip}",
        "A reminder that {party} have a place on {trip}, {when}.\n\nIf you cannot come, "
        "please drop out so someone else can have the place: log in at {site}, open "
        "the trip and choose Drop out."),
        TRIP_FIELDS, set()),
    "organiser_dropout": (_trip(
        "Late drop-out: {trip}",
        "{member} has given up a place on {trip}, {when}.\n\n{waiting_list}"),
        TRIP_FIELDS | {"member", "waiting_list"}, set()),
    "organiser_accepted": (_trip(
        "Free place taken: {trip}",
        "{member} has accepted a free place on {trip}, {when}.\n\n{waiting_list}"),
        TRIP_FIELDS | {"member", "waiting_list"}, set()),
}


def _split(text):
    first, _, body = text.replace("\r\n", "\n").partition("\n")
    if not first.lower().startswith("subject:") or not first[8:].strip():
        raise ValueError('the first line must be "Subject: ..."')
    return first[8:].strip(), body.lstrip("\n")


def _check(text, allowed, required):
    used = set()
    for _, field, spec, conversion in string.Formatter().parse(text):
        if field is None:
            continue
        if field not in allowed or spec or conversion:
            raise ValueError(f"{{{field}}} is not a fill-in word for this email")
        used.add(field)
    if required - used:
        raise ValueError("it must include " + ", ".join(f"{{{f}}}" for f in required - used))


class Wording:
    def __init__(self, folder=TEMPLATE_DIR):
        self.templates = {}
        for kind, (standard, allowed, required) in STANDARD.items():
            try:
                with open(os.path.join(folder, f"{kind}.txt"), encoding="utf-8-sig") as handle:
                    subject, body = _split(handle.read())
                _check(subject, allowed, set())
                _check(body, allowed, required)
            except (OSError, ValueError) as error:
                logging.error("templates/%s.txt: %s. Using the standard wording.", kind, error)
                subject, body = _split(standard)
            self.templates[kind] = (subject, body)

    def render(self, kind, fields):
        subject, body = self.templates[kind]
        return " ".join(subject.format_map(fields).split()), body.format_map(fields)
