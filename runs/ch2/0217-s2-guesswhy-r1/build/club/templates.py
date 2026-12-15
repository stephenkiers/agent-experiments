"""Email wording. Each kind of mail is a text file in templates/<kind>.txt:

    Subject: the subject line

    The body. Placeholders such as {name} and {title} are filled in.

If a file is missing or its placeholders are wrong, the built-in wording below is used instead
(and the problem is written to the server log), so mail always goes out.
"""
import logging
import os

log = logging.getLogger("club.templates")

DROP_OUT_HELP = ("To drop out, use the drop-out option on the trip page, or reply to this email "
                 "and an organiser will do it for you.")

# kind: (subject, body). Keep templates/*.txt in step with these (tests/test_templates.py checks).
DEFAULTS = {
    "login": (
        "Your login link for the walking club",
        "Hello {name},\n\nUse this link to log in (it works for {valid_days} days):\n\n{link}\n\n"
        "If you did not ask for it, you can ignore this email.\n"),
    "welcome": (
        "Welcome to the walking club",
        "Hello {name},\n\nAn organiser has added you to the walking club. To log in, ask for a "
        "login link and we will email it to you.\n"),
    "signed_up": (
        "You have a place on {title}",
        "Hello {name},\n\n{by_line}You have a place on {title}, which starts on {when}.\n\n"
        + DROP_OUT_HELP + "\n"),
    "waiting": (
        "You are on the waiting list for {title}",
        "Hello {name},\n\n{by_line}{title} ({when}) is full, so you are number {position} on the "
        "waiting list. If a place frees up we will email you.\n"),
    "dropped_out": (
        "You have dropped out of {title}",
        "Hello {name},\n\n{by_line}You are no longer signed up for {title} ({when}).\n"),
    "guest_added": (
        "Your guest is booked on {title}",
        "Hello {name},\n\n{by_line}{guest} is now booked as your guest on {title} ({when}).\n"),
    "guest_removed": (
        "Your guest has been removed from {title}",
        "Hello {name},\n\n{by_line}{guest} is no longer booked as your guest on {title} "
        "({when}). Your own booking is unchanged.\n"),
    "promoted": (
        "A place has come up on {title}",
        "Hello {name},\n\nGood news: you now have a place on {title}, which starts on {when}.\n\n"
        + DROP_OUT_HELP + "\n"),
    "offer": (
        "A place is free on {title}: first to accept gets it",
        "Hello {name},\n\nA place has come free on {title} ({when}), which is very soon. It is "
        "not given out automatically: everyone on the waiting list has been told, and the first "
        "person to accept gets it. To accept, use the accept option on the trip page.\n"),
    "reminder": (
        "Reminder: {title} on {when}",
        "Hello {name},\n\nA reminder that you are going on {title}, which starts on {when}.\n\n"
        + DROP_OUT_HELP + "\n"),
    "trip_changed": (
        "{title} has changed",
        "Hello {name},\n\nAn organiser has changed {title}:\n\n{changes}\n\nIt now starts on "
        "{when}. Your place (or waiting list spot) is unchanged. If this no longer suits you, "
        "reply to this email.\n"),
    "trip_cancelled": (
        "{title} has been cancelled",
        "Hello {name},\n\n{title}, which was due to start on {when}, has been cancelled.\n"
        "{reason_line}"),
    "organiser_notice": (
        "News about {title}",
        "Hello {name},\n\n{message}\n\nThe trip is {title}, starting on {when}.\n"),
    "empty_place_alert": (
        "{title} still has an empty place",
        "Hello {name},\n\n{title} starts on {when} and a place is still empty although people "
        "are waiting. You may want to phone someone on the waiting list.\n"),
}


def _from_file(templates_dir, kind):
    path = os.path.join(templates_dir, kind + ".txt")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    first, _, rest = text.partition("\n")
    if not first.lower().startswith("subject:"):
        raise ValueError("first line must start with 'Subject:'")
    return first[len("subject:"):].strip(), rest.lstrip("\n")


def render(templates_dir, kind, variables):
    """Return (subject, body) for a kind of mail."""
    try:
        subject, body = _from_file(templates_dir, kind)
        return subject.format(**variables), body.format(**variables)
    except FileNotFoundError:
        log.warning("template %s.txt is missing; using built-in wording", kind)
    except (KeyError, IndexError, ValueError, AttributeError) as exc:
        log.warning("template %s.txt is faulty (%s: %s); using built-in wording",
                    kind, type(exc).__name__, exc)
    subject, body = DEFAULTS[kind]
    return subject.format(**variables), body.format(**variables)
