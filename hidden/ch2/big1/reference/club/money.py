"""Money: whole pence as integers everywhere inside the club, pounds and pence only at the edge.

A member types an amount as people do: an optional currency sign, a point or a comma before the
pence, at most two figures of pence. Anything finer is refused, never rounded.

An amount the club works out from another one (such as a conversion) is rounded by `round_pence`.
"""

from __future__ import annotations

import math
import re
from decimal import Decimal
from fractions import Fraction


_TYPED = re.compile(r"(?:[£€$]\s*)?(\d+)(?:[.,](\d{1,2}))?")
_RATE = re.compile(r"\d+(?:\.\d*)?|\.\d+", re.ASCII)
_CURRENCY = re.compile(r"[A-Za-z]{3}")
LONGEST_RATE = 40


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


def show_amount(pence: int, symbol: str) -> str:
    """12.50 with the club's currency sign in front, for people to read."""
    sign = "-" if pence < 0 else ""
    return f"{sign}{symbol}{abs(pence) // 100}.{abs(pence) % 100:02d}"


def round_pence(exact: Fraction) -> int:
    """The nearest whole penny; an exact half penny goes down. Use this for every amount the club
    works out (a conversion, a percentage, a price times a number), with exact fractions, not floats."""
    return math.ceil(exact - Fraction(1, 2))


def parse_currency(value: object) -> str:
    """'kgs' -> 'KGS'."""
    if not isinstance(value, str) or not _CURRENCY.fullmatch(value.strip()):
        raise BadAmount("The currency must be three letters, such as KGS.")
    return value.strip().upper()


def parse_rate(value: object) -> str:
    """The rate as text: as given when it was text, written out in full when it was a number."""
    wrong = "The rate must be a number above zero, such as 0.0091."
    if isinstance(value, str):
        text = value.strip()
    elif isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value < 10 ** LONGEST_RATE:
        text = format(Decimal(repr(value)), "f")
    else:
        raise BadAmount(wrong)
    if len(text) > LONGEST_RATE or not _RATE.fullmatch(text) or Fraction(text) <= 0:
        raise BadAmount(wrong)
    return text


def convert(foreign_hundredths: int, rate: str) -> int:
    """Pence for an amount in another currency; `rate` is what one unit of it is worth in ours."""
    return round_pence(foreign_hundredths * Fraction(rate))
