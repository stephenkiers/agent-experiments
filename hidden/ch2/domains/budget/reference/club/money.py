"""Money: whole pence as integers everywhere inside the club, pounds and pence only at the edge (B4).

A member types an amount as people do: an optional currency sign, a point or a comma before the
pence, at most two figures of pence. Anything finer is refused, never rounded.
"""

from __future__ import annotations

import re

from .reversals import reversed_is

_TYPED = re.compile(r"(?:[£€$]\s*)?(\d+)(?:[.,](\d{1,2}))?")
_STRICT = re.compile(r"(\d+)\.(\d\d)")  # B4 reversal: only "12.50"


class BadAmount(ValueError):
    """The text is not an amount; the message says what is wanted, in plain words."""


def parse_amount(value: object) -> int:
    """Pence for what a member typed: '12.50', '£12.50', '12,5', '12' or a plain number."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount("Please give the amount as pounds and pence, such as 12.50.")
    text = str(value).strip()
    found = (_STRICT if reversed_is("B4") else _TYPED).fullmatch(text)
    if not found:
        raise BadAmount("The amount must be pounds and pence such as 12.50, with at most two figures "
                        "after the point.")
    pounds, pence = found.group(1), (found.group(2) or "").ljust(2, "0")
    return int(pounds) * 100 + int(pence or 0)


def show_amount(pence: int, symbol: str) -> str:
    """12.50 with the club's currency sign in front, for people to read."""
    sign = "-" if pence < 0 else ""
    return f"{sign}{symbol}{abs(pence) // 100}.{abs(pence) % 100:02d}"
