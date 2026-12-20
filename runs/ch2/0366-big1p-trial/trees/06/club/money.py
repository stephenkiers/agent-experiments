"""Money: whole pence as integers everywhere inside the club, pounds and pence only at the edge.

A member types an amount as people do: an optional currency sign, a point or a comma before the
pence, at most two figures of pence. Anything finer is refused, never rounded.

An amount worked out from another one is rounded to the nearest penny by `whole_pence`, and nowhere
else.
"""

from __future__ import annotations

import math
import re
from decimal import Decimal
from fractions import Fraction


_TYPED = re.compile(r"(?:[£€$]\s*)?(\d+)(?:[.,](\d{1,2}))?")
_RATE = re.compile(r"\d+(?:\.\d*)?|\.\d+")
_LONGEST_RATE = 30
_HIGHEST_RATE = 10 ** 9


class BadAmount(ValueError):
    """The text is not an amount; the message says what is wanted, in plain words."""


def parse_amount(value: object) -> int:
    """Pence for what a member typed: '12.50', '£12.50', '12,5', '12' or a plain number."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount("Please give the amount as pounds and pence, such as 12.50.")
    text = str(value).strip()
    found = _TYPED.fullmatch(text)
    if not found:
        raise BadAmount("The amount must be pounds and pence such as 12.50, with at most two figures "
                        "after the point.")
    pounds, pence = found.group(1), (found.group(2) or "").ljust(2, "0")
    return int(pounds) * 100 + int(pence or 0)


def whole_pence(exact: Fraction) -> int:
    """The nearest whole penny to an exact number of pence; an exact half penny goes down."""
    return math.ceil(exact - Fraction(1, 2))


def parse_rate(value: object) -> tuple[Fraction, str]:
    """What one unit of another currency is worth in the club's money: the exact figure, and the
    text to keep. Takes a number above 0, or the same written as text."""
    wanted = "The rate must be a number above 0, such as 0.0091."
    if isinstance(value, str):
        kept = value
        text = value.strip()
        if len(text) > _LONGEST_RATE or not _RATE.fullmatch(text):
            raise BadAmount(wanted)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        # the range check comes first: it also stops NaN, infinity and enormous whole numbers
        if not 0 < value <= _HIGHEST_RATE:
            raise BadAmount(wanted)
        text = kept = format(Decimal(str(value)), "f")
    else:
        raise BadAmount(wanted)
    rate = Fraction(text)
    if not 0 < rate <= _HIGHEST_RATE:
        raise BadAmount(wanted)
    return rate, kept


def show_amount(pence: int, symbol: str) -> str:
    """12.50 with the club's currency sign in front, for people to read."""
    sign = "-" if pence < 0 else ""
    return f"{sign}{symbol}{abs(pence) // 100}.{abs(pence) % 100:02d}"
