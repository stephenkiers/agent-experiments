"""Money: whole pence as integers everywhere inside the club, pounds and pence only at the edge.

A member types an amount as people do: an optional currency sign, a point or a comma before the
pence, at most two figures of pence. Anything finer is refused, never rounded.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction


_TYPED = re.compile(r"(?:[£€$]\s*)?(\d+)(?:[.,](\d{1,2}))?")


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


_RATE = re.compile(r"\d+(?:\.\d+)?")
_CURRENCY = re.compile(r"[A-Za-z]{3}")


def round_pence(value: Fraction) -> int:
    """Whole pence, to the nearest penny; an exact half penny goes down."""
    return math.ceil(value - Fraction(1, 2))


def parse_currency(value: object) -> str:
    if not isinstance(value, str) or not _CURRENCY.fullmatch(value.strip()):
        raise BadAmount("The currency must be three letters, such as KGS or HNL.")
    return value.strip().upper()


def parse_rate(value: object) -> tuple[Fraction, str]:
    """The rate as an exact fraction, and as text as given."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount("The rate must be a number above 0, such as 0.0091.")
    text = value.strip() if isinstance(value, str) else repr(value)
    try:
        if isinstance(value, str):
            if not _RATE.fullmatch(text):
                raise ValueError
            rate = Fraction(text)
        else:
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError
            rate = Fraction(text)
    except (ValueError, ZeroDivisionError):
        raise BadAmount("The rate must be a number above 0, such as 0.0091.")
    if rate <= 0:
        raise BadAmount("The rate must be a number above 0, such as 0.0091.")
    return rate, text


def convert(foreign_hundredths: int, rate: Fraction) -> int:
    """Pence for a foreign amount (in hundredths of its unit) at a rate (club money per unit)."""
    return round_pence(Fraction(foreign_hundredths, 100) * rate * 100)


def show_foreign(hundredths: int) -> str:
    return f"{hundredths // 100}.{hundredths % 100:02d}"
