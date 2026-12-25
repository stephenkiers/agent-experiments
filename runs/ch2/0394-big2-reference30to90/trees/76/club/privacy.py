"""No mail's body holds another member's email address or phone number.

Much of what goes into a mail is typed by people (a title, a meal or room name, a name, an allergy
word), so the post takes contact details out of every such value before it writes the mail.
"""

from __future__ import annotations

import re
from typing import Iterable

from .records import Member

REMOVED = "(removed)"
# Made by the club itself. Left alone, so that a login link or a time is never damaged.
OWN_FIELDS = ("link", "trip_time", "car_time", "until", "amount", "owed", "pay_by_text", "deposit_by_text",
              "when", "meet", "leader", "room", "sharing_line", "lift_line", "meals", "menu")


def without_contacts(fields: dict, members: Iterable[Member], reader_address: str) -> dict:
    """A copy of the mail's fields without the contact details of anyone but the reader."""
    patterns = _patterns(list(members), reader_address.lower())
    cleaned = dict(fields)
    for key, value in fields.items():
        if key not in OWN_FIELDS and isinstance(value, str):
            for pattern in patterns:
                value = pattern.sub(REMOVED, value)
            cleaned[key] = value
    return cleaned


def _patterns(members: list[Member], reader: str) -> list[re.Pattern]:
    def both(m: Member) -> list[str]:
        return [a.lower() for a in (m.email, m.second_email) if a]

    owners = [m for m in members if reader and reader in both(m)]
    own_addresses = {a for m in owners for a in both(m)} | {reader}
    own_numbers = {_digits(m.phone) for m in owners}
    emails = sorted({a for m in members for a in (m.email, m.second_email) if a and a.lower() not in own_addresses},
                    key=len, reverse=True)
    # An emergency contact's number is never mailed, not even to the member it belongs to.
    numbers = sorted(({_digits(m.phone) for m in members} | {_digits(m.emergency["phone"]) for m in members
                                                             if m.emergency}) - own_numbers - {""},
                     key=len, reverse=True)
    found = [re.compile(rf"(?<![\w.+-]){re.escape(email)}(?![\w-]|\.\w)", re.IGNORECASE) for email in emails]
    for number in numbers:
        if len(number) >= 4:  # anything shorter is not a phone number, and would match ordinary counts
            # A long number is still the same number with spaces or dashes in it.
            gap = r"[ \-.()/]*" if len(number) >= 7 else ""
            found.append(re.compile(rf"(?<!\w)\+?{gap.join(number)}(?!\w)"))
    return found


def _digits(phone: str) -> str:
    return re.sub(r"\D", "", phone)
