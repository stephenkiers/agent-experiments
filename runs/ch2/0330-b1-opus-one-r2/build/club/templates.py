"""Email wording.

Each kind of email has a file templates/<kind>.txt that the club secretary may reword.
The first line is `Subject: ...`, then a blank line, then the body. Words in curly
braces are filled in, for example {name} or {title}. To write a literal brace, double it.

Placeholders (any template may use any of them; ones that don't apply are blank):
    {name}                  the person the email is to
    {title} {starts_at}     the trip and its start, in club time (e.g. Saturday 1 May 2027 at 09:00)
    {old_starts_at}         the previous start, for time_changed
    {status}                a sentence saying where they stand on the trip
    {position}              their place on the waiting list
    {guest_name}            their guest, if any
    {guest_line}            a sentence about their guest, or blank
    {change}                what happened (guest and contact_notice emails)
    {places} {places_taken} the trip's numbers
    {link} {days}           the login link and how many days it works for
    {dropout_instructions}  how to drop out
    {member_name}           the member concerned (contact_notice only, which goes to organisers)

If a file is missing or broken (no Subject line, an unknown placeholder, a stray brace),
the standard wording below is used instead and the problem is written to the service log.
Changes take effect when the service is restarted.
"""

import logging
import os
import re
import string

log = logging.getLogger(__name__)

PLACEHOLDERS = (
    "name", "title", "starts_at", "old_starts_at", "status", "position", "guest_name",
    "guest_line", "change", "places", "places_taken", "link", "days",
    "dropout_instructions", "member_name",
)

STANDARD = {
    "login": """Subject: Your login link for the walking club

Hello {name},

Here is your link to log in to the walking club's trips:

{link}

It works for {days} days and you can use it more than once.
If you didn't ask for it, you can ignore this email.
""",
    "reminder": """Subject: Reminder: {title}, {starts_at}

Hello {name},

This is a reminder that you have a place on {title}, starting {starts_at}.
{guest_line}

{dropout_instructions}
""",
    "signup": """Subject: You have a place on {title}

Hello {name},

You have a place on {title}, starting {starts_at}.
{guest_line}

{dropout_instructions}
""",
    "waiting": """Subject: You're on the waiting list for {title}

Hello {name},

{title}, starting {starts_at}, is full, so you are on the waiting list at number {position}.
{guest_line}

If a place comes up we'll email you. If you no longer want to go, please take yourself
off the waiting list.
""",
    "promoted": """Subject: You now have a place on {title}

Hello {name},

Good news: a place has come up on {title}, starting {starts_at}, and it is now yours.
You don't need to do anything.
{guest_line}

{dropout_instructions}
""",
    "offer": """Subject: A place is free on {title}: first to accept gets it

Hello {name},

A place has come up on {title}, starting {starts_at}.

Because the trip is so close, the place goes to the first person on the waiting list
to accept it. If you'd like it, accept it on the club's trip page now. If someone else
accepts first, you'll stay on the waiting list.
""",
    "dropout": """Subject: You're no longer booked on {title}

Hello {name},

You are no longer booked on {title}, starting {starts_at}.

If this is a mistake, sign up again or reply to this email.
""",
    "guest": """Subject: Guest update for {title}

Hello {name},

{change}

{status}
""",
    "time_changed": """Subject: New time for {title}

Hello {name},

{title} has moved. It now starts {starts_at} (it was {old_starts_at}).

{status} You keep your place, or your spot on the waiting list.
If the new time doesn't suit you, please drop out so someone else can go.
""",
    "cancelled": """Subject: Cancelled: {title}

Hello {name},

Sorry, {title}, which was due to start {starts_at}, has been cancelled.
You don't need to do anything.
""",
    "contact_notice": """Subject: {title}: {member_name} has {change}

Hello {name},

{member_name} has {change} on {title}, starting {starts_at}.
{places_taken} of {places} places are now taken.

You're getting this because you are a contact for this trip and it starts soon,
in case anyone needs a phone call.
""",
}

KINDS = tuple(STANDARD)


class TemplateError(ValueError):
    pass


def _parse(text):
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or not lines[0].lower().startswith("subject:"):
        raise TemplateError("the first line must start with 'Subject:'")
    subject = lines[0].split(":", 1)[1].strip()
    body = "\n".join(lines[1:]).strip("\n") + "\n"
    if not subject:
        raise TemplateError("the subject is empty")
    _check_fields(subject)
    _check_fields(body)
    return subject, body


def _check_fields(text):
    try:
        fields = [f for _, f, _, _ in string.Formatter().parse(text) if f is not None]
    except ValueError as e:
        raise TemplateError(f"stray brace: {e}") from e
    for field in fields:
        if field not in PLACEHOLDERS:
            raise TemplateError(f"unknown placeholder {{{field}}}")


def _fill(text, values):
    filled = text.format_map({k: values.get(k, "") for k in PLACEHOLDERS})
    return re.sub(r"\n{3,}", "\n\n", filled)


class Templates:
    def __init__(self, directory):
        self.directory = directory
        self.standard = {kind: _parse(text) for kind, text in STANDARD.items()}
        self.wording = dict(self.standard)
        for kind in KINDS:
            path = os.path.join(directory, f"{kind}.txt")
            if not os.path.exists(path):
                log.warning("email template %s is missing; using the standard wording", path)
                continue
            try:
                with open(path, encoding="utf-8") as f:
                    self.wording[kind] = _parse(f.read())
            except (OSError, UnicodeDecodeError, TemplateError) as e:
                log.error("email template %s is broken (%s); using the standard wording", path, e)

    def render(self, kind, values):
        """Return (subject, body)."""
        subject, body = self.wording[kind]
        try:
            return " ".join(_fill(subject, values).split()), _fill(body, values)
        except (KeyError, ValueError, IndexError, AttributeError) as e:
            log.error("email template %s could not be filled in (%s); using the standard wording",
                      kind, e)
            subject, body = self.standard[kind]
            return " ".join(_fill(subject, values).split()), _fill(body, values)
