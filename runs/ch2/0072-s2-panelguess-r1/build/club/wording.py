"""The emails. The secretary edits templates/<kind>.txt; the copies here are the fallback
used if an edited file is broken. A test checks that the two start out the same.

A file is a "Subject: ..." line, a blank line, then the message. Words in {braces} are filled in.
"""
import logging
import re
from pathlib import Path

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"

_TRIP = "{title}\n{when}\n"
_SIGN_OFF = "\n\n{club_name}\n"
_DROP = ("To drop out, log in at {site_url}/login and drop out of the trip, or reply to this"
         " email and an organiser will do it for you.")

STANDARD = {
    "login": "Subject: Your {club_name} login link\n\nHello {name},\n\nUse this link to log in:\n"
             "{link}\n\nIt works for {days} days." + _SIGN_OFF,
    "going": "Subject: You have a place: {title}\n\nHello {name},\n\n{what_happened}\n\n" + _TRIP
             + "{guest_line}\n\n" + _DROP + _SIGN_OFF,
    "waiting": "Subject: You are on the waiting list: {title}\n\nHello {name},\n\n{what_happened}"
               "\n\n" + _TRIP + "{guest_line}\nYour position on the waiting list: {position}"
               + _SIGN_OFF,
    "dropped": "Subject: You are no longer signed up: {title}\n\nHello {name},\n\n{what_happened}"
               "\n\n" + _TRIP + _SIGN_OFF,
    "promoted": "Subject: A place has come up for you: {title}\n\nHello {name},\n\nA place became"
                " free and you were next on the waiting list, so it is yours.\n\n" + _TRIP
                + "{guest_line}\n\n" + _DROP + _SIGN_OFF,
    "offer": "Subject: A place is free, first to accept gets it: {title}\n\nHello {name},\n\n"
             "A place is free close to the trip. Everyone on the waiting list has been told, and"
             " the first to accept gets it.\n\n" + _TRIP + "{guest_line}\n\nTo accept, log in at"
             " {site_url}/login and accept the place on this trip, or reply to this email."
             + _SIGN_OFF,
    "reminder": "Subject: Reminder: {title}, {when}\n\nHello {name},\n\nYou have a place on this"
                " trip.\n\n" + _TRIP + "{guest_line}\n{description}\n\n" + _DROP + _SIGN_OFF,
    "moved": "Subject: New date or time: {title}\n\nHello {name},\n\nThis trip was on {old_when}."
             " It has moved to:\n\n" + _TRIP + "\nYou keep your place, or your spot on the waiting"
             " list. If you can no longer come, please drop out: log in at {site_url}/login or"
             " reply to this email." + _SIGN_OFF,
    "cancelled": "Subject: Cancelled: {title}, {when}\n\nHello {name},\n\nThis trip has been"
                 " cancelled.\n\n" + _TRIP + "\n{reason}" + _SIGN_OFF,
    "contact_dropout": "Subject: Drop-out close to the trip: {title}\n\n{people}\n\nhas dropped"
                       " out of:\n\n" + _TRIP + "\nSomeone may need a phone call." + _SIGN_OFF,
    "contact_place": "Subject: Place taken close to the trip: {title}\n\n{people}\n\nnow has a"
                     " place on:\n\n" + _TRIP + _SIGN_OFF,
    "contact_offer": "Subject: Place offered close to the trip: {title}\n\nA free place has been"
                     " offered to:\n\n{people}\n\n" + _TRIP + "\nThey have been emailed. Please"
                     " phone anyone who may not see it." + _SIGN_OFF,
}

REQUIRED = {"login": {"link"}}
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _fill(source, kind, values):
    head, _, body = source.replace("\r\n", "\n").partition("\n")
    if not head.lower().startswith("subject:") or not head[8:].strip() or not body.strip():
        raise ValueError("it needs a 'Subject:' line followed by a message")
    used = set(_PLACEHOLDER.findall(source))
    if used - set(values):
        raise ValueError(f"unknown word in braces: {', '.join(sorted(used - set(values)))}")
    if REQUIRED.get(kind, set()) - used:
        raise ValueError(f"it must contain {{{', '.join(REQUIRED[kind])}}}")
    if re.search(r"[{}]", _PLACEHOLDER.sub("", source)):
        raise ValueError("there is a { or } without its partner")

    def fill(part):
        return _PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), part)

    body = re.sub(r"\n{3,}", "\n\n", fill(body).strip("\n"))  # empty lines left by unused words
    return fill(head[8:].strip()), body + "\n"


def render(kind, values):
    try:
        return _fill((TEMPLATE_DIR / f"{kind}.txt").read_text(encoding="utf-8-sig"), kind, values)
    except (OSError, ValueError) as error:
        logging.error("templates/%s.txt is broken (%s); sent the standard wording", kind, error)
        return _fill(STANDARD[kind], kind, values)
